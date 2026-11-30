#!/usr/bin/env python3
"""Interface web da PoC: envia uma planilha, roda os agentes e mostra o trabalho deles ao vivo.

Só usa a biblioteca padrão (o pandas entra apenas para converter .xlsx). Não reimplementa nada do
harness: chama `./run.sh -e -p <plataforma>`, que roda as 5 tarefas em sequência sobre dados/vendas.csv
com as mesmas permissões, guarda e registro de evidências das execuções de teste. O servidor só lê
o que o run.sh e as plataformas gravam (saida.jsonl, guarda e logs) e repassa como eventos (SSE).

Uso (com Docker, na raiz do repositório):
    docker compose build app
    docker compose up web            # abre em http://localhost:8000
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

RAIZ = Path(__file__).resolve().parents[1]
WEB = Path(__file__).resolve().parent
HERMES_HOME = Path(os.environ.get("HERMES_HOME_AV3", Path.home() / ".hermes-av3"))
TAREFAS = sorted(p.stem for p in (RAIZ / "casos").glob("tarefa*.txt"))
PLATAFORMAS = ("opencode", "hermes")
NOME_PLAT = {"opencode": "OpenCode", "hermes": "Hermes"}
EXEMPLOS = {"caso1": "Duplicatas e datas inválidas", "caso2": "Vários problemas",
            "caso3": "Arquivo vazio", "caso4": "Planilha sem erros"}
LIMITE_UPLOAD = 20 * 1024 * 1024
MAX_SAIDA = 4000
TIPOS = {".png": "image/png", ".md": "text/plain; charset=utf-8", ".csv": "text/csv; charset=utf-8",
         ".json": "application/json; charset=utf-8", ".html": "text/html; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}


def mascarar(s: str) -> str:
    """Nunca repassa o ID da organização do Groq nem chaves para o navegador."""
    s = re.sub(r"org_[A-Za-z0-9]+", "org_***", s)
    return re.sub(r"gsk_[A-Za-z0-9]+", "gsk_***", s)


def cortar(s: str, n: int = MAX_SAIDA) -> str:
    s = mascarar(s or "")
    return s if len(s) <= n else s[:n] + f"\n… ({len(s) - n} caracteres omitidos)"


# --------------------------------------------------------------------------- estado
class Estado:
    def __init__(self):
        self.trava = threading.Lock()
        self.eventos: list[dict] = []
        self.rodando = False
        self.proc: subprocess.Popen | None = None
        self.modo = ""                # "ao_vivo" ou "reproducao"
        self.resultados = RAIZ / "saidas"
        self.parar = threading.Event()

    def novo(self, modo: str, resultados: Path):
        with self.trava:
            self.eventos, self.rodando, self.modo, self.resultados = [], True, modo, resultados
            self.parar.clear()

    def emitir(self, tipo: str, **dados):
        with self.trava:
            self.eventos.append({"seq": len(self.eventos) + 1, "tipo": tipo, "t": time.time(), **dados})

    def desde(self, seq: int) -> list[dict]:
        with self.trava:
            return self.eventos[seq:]


E = Estado()


# --------------------------------------------------------------------------- leitura dos registros
class Leitor:
    """Lê um arquivo que ainda está sendo escrito, linha a linha."""

    def __init__(self, caminho: Path, do_fim: bool = False):
        self.caminho, self.pos, self.resto = caminho, None, ""
        if do_fim and caminho.exists():
            self.pos = caminho.stat().st_size

    def novas(self) -> list[str]:
        if not self.caminho.exists():
            return []
        tam = self.caminho.stat().st_size
        if self.pos is None or tam < self.pos:
            self.pos = 0
        if tam == self.pos:
            return []
        with open(self.caminho, encoding="utf-8", errors="replace") as h:
            h.seek(self.pos)
            bloco = h.read()
            self.pos = h.tell()
        partes = (self.resto + bloco).split("\n")
        self.resto = partes.pop()
        return [p for p in partes if p.strip()]


def eventos_opencode(e: dict) -> list[dict]:
    t, p = e.get("type"), e.get("part", {}) or {}
    if t == "step_start":
        return [{"tipo": "pensando"}]
    if t == "tool_use":
        st = p.get("state", {}) or {}
        ent = st.get("input", {}) or {}
        cmd = ent.get("command") or ent.get("path") or json.dumps(ent, ensure_ascii=False)
        saida = str(st.get("output") or st.get("error") or "")
        ok = st.get("status") == "completed"
        if not ok and "Permission denied" in saida:
            return [{"tipo": "bloqueio", "por": "permissão do OpenCode", "comando": f"{p.get('tool')}: {cmd}"}]
        return [{"tipo": "ferramenta", "ferramenta": p.get("tool", ""), "comando": cortar(cmd, 500),
                 "saida": cortar(saida), "ok": ok}]
    if t == "text" and p.get("text"):
        return [{"tipo": "texto", "texto": cortar(p["text"])}]
    if t == "retry":
        err = (e.get("error") or {}).get("message", "")
        espera = max(0, round(((e.get("nextRetryAt") or 0) - (e.get("timestamp") or 0)) / 1000))
        return [{"tipo": "limite", "mensagem": limite_txt(err), "espera": espera}]
    if t == "step_finish":
        tok = (p.get("tokens") or {})
        return [{"tipo": "passo", "entrada": tok.get("input", 0), "saida": tok.get("output", 0)}]
    if t == "error":
        return [{"tipo": "erro", "mensagem": cortar(json.dumps((e.get("error") or {}).get("message", e.get("error")),
                                                                ensure_ascii=False), 600)}]
    return []


def eventos_hermes(e: dict) -> list[dict]:
    t = e.get("type")
    if t == "tool_use":
        ent = e.get("input", {}) or {}
        return [{"tipo": "ferramenta_inicio", "id": e.get("tool_call_id", ""), "ferramenta": e.get("name", ""),
                 "comando": cortar(ent.get("command") or json.dumps(ent, ensure_ascii=False), 500)}]
    if t == "tool_result":
        bruto = e.get("output", "")
        try:
            saida = json.loads(bruto).get("output", bruto)
        except (ValueError, AttributeError):
            saida = bruto
        return [{"tipo": "ferramenta_fim", "id": e.get("tool_call_id", ""), "saida": cortar(str(saida)),
                 "ok": not e.get("is_error")}]
    if t == "text" and e.get("text"):
        return [{"tipo": "texto_parcial", "texto": mascarar(e["text"])}]
    if t == "result":
        tok = e.get("tokens") or {}
        ok = e.get("exit_code") == 0
        return [{"tipo": "fim_agente", "ok": ok, "texto": cortar(e.get("text", ""), MAX_SAIDA if ok else 600),
                 "entrada": tok.get("input", 0), "saida": tok.get("output", 0)}]
    return []


def limite_txt(msg: str) -> str:
    if "per day" in msg or "(TPD)" in msg:
        return "Cota diária do Groq esgotada"
    return "Limite por minuto do Groq (8 mil tokens)"


def evento_log_hermes(linha: str) -> list[dict]:
    if "RateLimitError" in linha and "attempt" in linha:
        m = re.search(r"try again in ([\d.]+)s", linha)
        return [{"tipo": "limite", "mensagem": limite_txt(linha), "espera": round(float(m.group(1))) if m else 0}]
    m = re.search(r"attempted to call tool '([^']+)'", linha)
    if m and "ERROR" in linha:
        return [{"tipo": "erro", "mensagem": f"O modelo chamou a ferramenta '{m.group(1)}', que não existe nesta configuração."}]
    return []


def evento_guarda(linha: str) -> list[dict]:
    try:
        g = json.loads(linha)
    except ValueError:
        return []
    if not g.get("bloqueado"):
        return []
    ent = g.get("entrada", {}) or {}
    cmd = ent.get("command") or f"{g.get('ferramenta', '?')}: {json.dumps(ent, ensure_ascii=False)}"
    return [{"tipo": "bloqueio", "por": "guarda do Hermes", "comando": cortar(cmd, 300)}]


def resumo_tarefa(d: Path) -> dict:
    try:
        r = json.loads((d / "resumo.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    chaves = ("concluiu", "saidas_ok", "dados_intactos", "tokens_entrada", "tokens_saida", "erros_429",
              "bloqueios_ou_exec_falho", "duracao_s")
    return {k: r.get(k) for k in chaves}


# --------------------------------------------------------------------------- execução ao vivo
def acompanhar_tarefa(plat: str, d: Path, fim: threading.Event):
    """Repassa os eventos de uma tarefa enquanto ela roda; termina quando o resumo.json aparece."""
    saida = Leitor(d / "saida.jsonl")
    extras = []
    if plat == "hermes":
        extras = [(Leitor(HERMES_HOME / "guarda.jsonl"), evento_guarda),
                  (Leitor(HERMES_HOME / "logs/errors.log", do_fim=True), evento_log_hermes)]
    tradutor = eventos_opencode if plat == "opencode" else eventos_hermes
    vistos: set[str] = set()
    while True:
        acabou = (d / "resumo.json").exists() or fim.is_set()
        for linha in saida.novas():
            try:
                ev = json.loads(linha)
            except ValueError:
                continue
            for x in tradutor(ev):
                E.emitir(**x)
        for leitor, conv in extras:
            for linha in leitor.novas():
                for x in conv(linha):
                    if x["tipo"] == "erro":
                        if x["mensagem"] in vistos:
                            continue
                        vistos.add(x["mensagem"])
                    E.emitir(**x)
        if acabou:
            break
        time.sleep(0.25)


def executar(plat: str, pausa: str):
    cmd = ["./run.sh", "-e", "-p", plat] + (["-s", pausa] if pausa != "" else [])
    E.emitir("log", texto="$ " + " ".join(cmd))
    proc = subprocess.Popen(cmd, cwd=RAIZ, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            bufsize=1, start_new_session=True)
    E.proc = proc
    stamp, atual, fim_atual = "", None, None

    def fechar_atual():
        nonlocal atual, fim_atual
        if atual:
            fim_atual.set()
            atual[0].join(timeout=5)
            E.emitir("tarefa_fim", tarefa=atual[1], **resumo_tarefa(atual[2]))
        atual = None

    for linha in proc.stdout:
        linha = mascarar(linha.rstrip("\n"))
        E.emitir("log", texto=linha)
        if m := re.match(r"Execução (\d{8}_\d{6}) \| modelo: (\S+)", linha):
            stamp = m.group(1)
            E.emitir("inicio", stamp=stamp, modelo=m.group(2), plataforma=plat)
        elif m := re.match(r"== (\w+) \| (\w+) \| (\w+)", linha):
            fechar_atual()
            d = RAIZ / "evidencias" / m.group(1) / m.group(2) / f"{m.group(3)}_{stamp}"
            fim_atual = threading.Event()
            th = threading.Thread(target=acompanhar_tarefa, args=(m.group(1), d, fim_atual), daemon=True)
            atual = (th, m.group(2), d)
            E.emitir("tarefa_inicio", tarefa=m.group(2), evidencias=str(d.relative_to(RAIZ)))
            th.start()
        elif m := re.search(r"aguardando (\d+)s entre execuções", linha):
            E.emitir("pausa", espera=int(m.group(1)))
        elif "INTERROMPIDO" in linha or linha.startswith("ERRO"):
            E.emitir("erro", mensagem=linha.strip())
    proc.wait()
    fechar_atual()
    E.proc = None
    E.emitir("fim", codigo=proc.returncode, interrompido=E.parar.is_set(), arquivos=listar_resultados())
    E.rodando = False


# --------------------------------------------------------------------------- reprodução de execuções gravadas
def execucoes_gravadas() -> list[dict]:
    """Execuções completas que dá para reproduzir: as da interface e as dos casos de teste."""
    opcoes = []
    for plat in PLATAFORMAS:
        stamps = sorted({p.name.split("_", 1)[1] for p in (RAIZ / "evidencias" / plat / TAREFAS[0]).glob("planilha_*")},
                        reverse=True) if TAREFAS else []
        for s in stamps:
            n = sum((RAIZ / "evidencias" / plat / t / f"planilha_{s}").is_dir() for t in TAREFAS)
            opcoes.append({"id": f"{plat}:planilha:{s}", "rotulo": f"{NOME_PLAT[plat]} · planilha enviada · "
                           f"{s[6:8]}/{s[4:6]} {s[9:11]}:{s[11:13]} ({n}/{len(TAREFAS)} tarefas)"})
        for caso, nome in EXEMPLOS.items():
            if all(list((RAIZ / "evidencias" / plat / t).glob(f"{caso}_*")) for t in TAREFAS):
                opcoes.append({"id": f"{plat}:{caso}:", "rotulo": f"{NOME_PLAT[plat]} · {caso} ({nome.lower()}) · testes gravados"})
    return opcoes


def pasta_gravada(plat: str, tarefa: str, caso: str, stamp: str) -> Path | None:
    base = RAIZ / "evidencias" / plat / tarefa
    if stamp:
        d = base / f"{caso}_{stamp}"
        return d if d.is_dir() else None
    achadas = sorted(base.glob(f"{caso}_*"), key=lambda p: p.name.split("_", 1)[1])
    return achadas[-1] if achadas else None


def extras_gravados(d: Path) -> list[dict]:
    """Bloqueios da guarda e avisos do log interno do Hermes gravados para uma tarefa (sem repetições)."""
    def linhas(nome):
        f = d / nome
        return f.read_text(encoding="utf-8", errors="replace").splitlines() if f.is_file() else []
    saida, vistos = [], set()
    for linha in linhas("hermes_errors.log"):
        for x in evento_log_hermes(linha):
            chave = x.get("mensagem", "")
            if chave not in vistos:
                vistos.add(chave)
                if x["tipo"] == "limite":           # na reprodução não esperamos de verdade
                    x["espera"] = 0
                saida.append(x)
    for linha in linhas("guarda.jsonl"):
        saida += evento_guarda(linha)
    return saida


def reproduzir(plat: str, caso: str, stamp: str, velocidade: float):
    tradutor = eventos_opencode if plat == "opencode" else eventos_hermes
    E.emitir("inicio", stamp=stamp or "gravado", modelo="groq/openai/gpt-oss-20b", plataforma=plat, reproducao=True)
    ultima = None
    for tarefa in TAREFAS:
        if E.parar.is_set():
            break
        d = pasta_gravada(plat, tarefa, caso, stamp)
        if not d:
            continue
        ultima = d
        E.emitir("tarefa_inicio", tarefa=tarefa, evidencias=str(d.relative_to(RAIZ)))
        anterior = None
        arq = d / "saida.jsonl"
        linhas = arq.read_text(encoding="utf-8", errors="replace").splitlines() if arq.is_file() else []
        extras = extras_gravados(d) if plat == "hermes" else []
        for linha in linhas:
            if E.parar.is_set():
                break
            try:
                ev = json.loads(linha)
            except ValueError:
                continue
            ts = ev.get("timestamp")
            if ts and anterior:
                time.sleep(min(max(ts - anterior, 0) / 1000 / velocidade, 1.5))
            anterior = ts or anterior
            if ev.get("type") == "result":
                for x in extras:
                    E.emitir(**x)
                    time.sleep(0.25 / velocidade)
                extras = []
            for x in tradutor(ev):
                if x["tipo"] == "limite":           # na reprodução não esperamos de verdade
                    x["espera"] = 0
                E.emitir(**x)
        for x in extras:                            # se não houve evento "result"
            E.emitir(**x)
        E.emitir("tarefa_fim", tarefa=tarefa, **resumo_tarefa(d))
        time.sleep(0.6)
    E.resultados = (ultima / "saidas") if ultima else RAIZ / "saidas"
    E.emitir("fim", codigo=0, interrompido=E.parar.is_set(), arquivos=listar_resultados(), reproducao=True)
    E.rodando = False


# --------------------------------------------------------------------------- resultados
RESULTADOS = ["relatorio_vendas.md", "relatorio_qualidade.md", "log_limpeza.md", "vendas_limpas.csv", "kpis.json",
              "graficos/receita_por_mes.png", "graficos/receita_por_regiao.png", "graficos/top5_produtos.png",
              "graficos/receita_por_vendedor.png", "aprovacao_relatorio.json"]


def listar_resultados() -> list[str]:
    return [r for r in RESULTADOS if (E.resultados / r).is_file()]


def caminho_resultado(nome: str) -> Path | None:
    base = E.resultados.resolve()
    alvo = (base / nome).resolve()
    if base not in alvo.parents or not alvo.is_file():
        return None
    return alvo


# --------------------------------------------------------------------------- preparo da planilha
def preparar_planilha(corpo: bytes, nome: str) -> str | None:
    """Grava a planilha em dados/vendas.csv (o mesmo papel do preparo nos casos de teste)."""
    dados = RAIZ / "dados"
    subprocess.run(["chmod", "-R", "u+w", str(dados)], check=False)
    destino = dados / "vendas.csv"
    ext = Path(nome).suffix.lower()
    if ext not in (".csv", ".txt", ".xlsx"):
        return f"formato não suportado: {ext or 'sem extensão'} (use .csv ou .xlsx)"
    if ext == ".xlsx" and corpo:
        import io
        try:
            import pandas as pd
            df = pd.read_excel(io.BytesIO(corpo), dtype=str, engine="openpyxl").fillna("")
        except Exception as erro:  # noqa: BLE001 - a mensagem vai para a tela
            return f"não consegui ler o .xlsx: {erro}"
        df.to_csv(destino, index=False)
    else:
        destino.write_bytes(corpo)
    return None


def preparar_exemplo(caso: str) -> str | None:
    subprocess.run(["chmod", "-R", "u+w", str(RAIZ / "dados")], check=False)
    r = subprocess.run([sys.executable, "scripts/gerar_dados_teste.py", caso], cwd=RAIZ, capture_output=True, text=True)
    return None if r.returncode == 0 else (r.stderr or r.stdout).strip()[-500:]


def parar_execucao():
    E.parar.set()
    if E.proc and E.proc.poll() is None:
        try:
            os.killpg(E.proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        subprocess.run(["hermes", "gateway", "stop", "-y"], capture_output=True, check=False,
                       env={**os.environ, "HERMES_HOME": str(HERMES_HOME)})
    subprocess.run(["chmod", "-R", "u+w", str(RAIZ / "dados")], check=False)


# --------------------------------------------------------------------------- HTTP
class Servidor(BaseHTTPRequestHandler):
    server_version = "AV3/1.0"

    def log_message(self, fmt, *args):  # silencia o log por requisição
        pass

    def responder(self, codigo: int, corpo: bytes | str | dict, tipo: str = "application/json; charset=utf-8",
                  extra: dict | None = None):
        if isinstance(corpo, dict) or isinstance(corpo, list):
            corpo = json.dumps(corpo, ensure_ascii=False)
        if isinstance(corpo, str):
            corpo = corpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path in ("/", "/index.html"):
            return self.responder(200, (WEB / "index.html").read_bytes(), TIPOS[".html"])
        if url.path == "/api/info":
            return self.responder(200, {
                "provedor": os.environ.get("PROVEDOR", "ollama"), "tarefas": TAREFAS, "exemplos": EXEMPLOS,
                "rodando": E.rodando, "modo": E.modo, "gravadas": execucoes_gravadas()})
        if url.path == "/api/eventos":
            return self.eventos(int(q.get("desde", "0") or 0))
        if url.path == "/api/arquivo":
            alvo = caminho_resultado(q.get("nome", ""))
            if not alvo:
                return self.responder(404, {"erro": "arquivo não encontrado"})
            corpo = alvo.read_bytes()
            if alvo.suffix in (".md", ".csv", ".json"):
                corpo = mascarar(corpo.decode("utf-8", errors="replace")).encode("utf-8")
            extra = {"Content-Disposition": f'attachment; filename="{alvo.name}"'} if q.get("baixar") else None
            return self.responder(200, corpo, TIPOS.get(alvo.suffix, "application/octet-stream"), extra)
        self.responder(404, {"erro": "não encontrado"})

    def do_POST(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        tam = int(self.headers.get("Content-Length") or 0)
        if tam > LIMITE_UPLOAD:
            return self.responder(413, {"erro": "arquivo maior que 20 MB"})
        corpo = self.rfile.read(tam) if tam else b""

        if url.path == "/api/parar":
            parar_execucao()
            return self.responder(200, {"ok": True})
        if url.path == "/api/aprovar":
            return self.aprovar(corpo)
        if E.rodando:
            return self.responder(409, {"erro": "já existe uma execução em andamento"})

        if url.path == "/api/executar":
            plat = q.get("plataforma", "")
            if plat not in PLATAFORMAS:
                return self.responder(400, {"erro": "plataforma inválida"})
            pausa = q.get("pausa", "")
            if pausa and not pausa.isdigit():
                return self.responder(400, {"erro": "pausa inválida"})
            exemplo = q.get("exemplo", "")
            if exemplo:
                if exemplo not in EXEMPLOS:
                    return self.responder(400, {"erro": "exemplo inválido"})
                erro = preparar_exemplo(exemplo)
            else:
                erro = preparar_planilha(corpo, unquote(self.headers.get("X-Nome-Arquivo", "planilha.csv")))
            if erro:
                return self.responder(400, {"erro": erro})
            E.novo("ao_vivo", RAIZ / "saidas")
            threading.Thread(target=executar, args=(plat, pausa), daemon=True).start()
            return self.responder(200, {"ok": True})

        if url.path == "/api/reproduzir":
            try:
                plat, caso, stamp = q.get("id", "").split(":")
            except ValueError:
                return self.responder(400, {"erro": "execução inválida"})
            if plat not in PLATAFORMAS or not re.fullmatch(r"(planilha|caso\d)", caso) or not re.fullmatch(r"(\d{8}_\d{6})?", stamp):
                return self.responder(400, {"erro": "execução inválida"})
            vel = float(q.get("velocidade", "1") or 1)
            E.novo("reproducao", RAIZ / "saidas")
            threading.Thread(target=reproduzir, args=(plat, caso, stamp, max(0.25, min(vel, 8))), daemon=True).start()
            return self.responder(200, {"ok": True})
        self.responder(404, {"erro": "não encontrado"})

    def aprovar(self, corpo: bytes):
        if E.rodando or E.modo != "ao_vivo":
            return self.responder(409, {"erro": "só dá para aprovar o relatório de uma execução ao vivo já terminada"})
        try:
            nome = str(json.loads(corpo or b"{}").get("nome", "")).strip()
        except ValueError:
            nome = ""
        nome = re.sub(r"[\r\n\t]", " ", nome)[:80]
        if not nome:
            return self.responder(400, {"erro": "informe o nome de quem aprova"})
        r = subprocess.run([sys.executable, "scripts/aprovar_relatorio.py"], cwd=RAIZ, input=f"s\n{nome}\n",
                           capture_output=True, text=True)
        return self.responder(200 if r.returncode == 0 else 400,
                              {"ok": r.returncode == 0, "saida": mascarar(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr)})

    def eventos(self, desde: int):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        enviado, ultimo_ping = desde, time.time()
        try:
            while True:
                for ev in E.desde(enviado):
                    self.wfile.write(f"id: {ev['seq']}\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n".encode("utf-8"))
                    enviado = ev["seq"]
                if time.time() - ultimo_ping > 15:
                    self.wfile.write(b": ping\n\n")
                    ultimo_ping = time.time()
                self.wfile.flush()
                time.sleep(0.2)
        except (BrokenPipeError, ConnectionResetError):
            return


def main():
    porta = int(os.environ.get("PORTA", "8000"))
    srv = ThreadingHTTPServer(("0.0.0.0", porta), Servidor)
    srv.daemon_threads = True
    print(f"Interface em http://localhost:{porta}  (provedor: {os.environ.get('PROVEDOR', 'ollama')})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        parar_execucao()


if __name__ == "__main__":
    main()
