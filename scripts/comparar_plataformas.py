#!/usr/bin/env python3
"""Monta a comparação OpenCode × Hermes a partir dos resumos e das pastas de evidência.

Uso (da raiz do repositório):
    python3 scripts/comparar_plataformas.py                 # grava docs/comparacao_plataformas.md
    python3 scripts/comparar_plataformas.py --graficos      # também grava os PNGs em docs/img/ (precisa de matplotlib)

Com Docker:
    docker compose run --rm --no-deps --entrypoint python3 app scripts/comparar_plataformas.py --graficos

Regras de seleção (todas as contagens vêm daqui, não de anotação manual):
- só entram linhas do Groq com o gpt-oss-20b (as tentativas com Ollama ficam de fora);
- só entram linhas cuja pasta de evidência existe (sem pasta, não há como conferir);
- se a mesma plataforma, tarefa e caso tiverem várias execuções válidas, vale a mais recente;
- a comparação usa só as combinações de tarefa e caso que existem nas DUAS plataformas.
"""
from __future__ import annotations

import argparse
import csv
import re
import statistics
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PLATAFORMAS = ["opencode", "hermes"]
NOMES = {"opencode": "OpenCode", "hermes": "Hermes"}
TAREFAS = {"tarefa1_validacao": "1. Validação", "tarefa2_limpeza": "2. Limpeza", "tarefa3_kpis": "3. KPIs",
           "tarefa4_graficos": "4. Gráficos", "tarefa5_relatorio": "5. Relatório"}
CASOS = {"caso1": "duplicatas e datas inválidas", "caso2": "vários problemas",
         "caso3": "arquivo vazio", "caso4": "sem erros"}
# Ambiente de cada execução, identificado pelos caminhos nos registros (/home/agente = Docker,
# /workspaces e /home/codespace = Codespaces). "*" = sem marca nos registros; inferido pelo
# horário ou pelo histórico do git.
AMBIENTE = {"20261127_134701": "Codespaces", "20261128_181140": "Codespaces*", "20261128_182502": "Codespaces",
            "20261129_092503": "Docker*", "20261129_101353": "Docker*"}
# Paleta validada (scripts/validate_palette.js da skill de visualização, superfície clara)
CORES = {"opencode": "#257de0", "hermes": "#f47230"}


def ler_linhas() -> list[dict]:
    linhas = []
    for arq in sorted((RAIZ / "evidencias/resumos").glob("run_*.csv")):
        with open(arq, encoding="utf-8", newline="") as h:
            for r in csv.DictReader(h):
                if r.get("provedor", "groq") not in ("groq", "") or "qwen" in r.get("modelo", ""):
                    continue
                if not re.fullmatch(r"caso\d+", r.get("caso", "")):   # execuções da interface web não são casos de teste
                    continue
                d = RAIZ / r["evidencias"]
                if not d.is_dir():
                    continue
                r["_dir"], r["_stamp"] = d, d.name.split("_", 1)[1]
                linhas.append(r)
    return linhas


def mais_recentes(linhas: list[dict]) -> dict[tuple, dict]:
    sel: dict[tuple, dict] = {}
    for r in sorted(linhas, key=lambda r: r["_stamp"]):
        sel[(r["plataforma"], r["tarefa"], r["caso"])] = r
    return sel


def num(r: dict, c: str) -> float:
    try:
        return float(r.get(c) or 0)
    except ValueError:
        return 0.0


def correta(r: dict) -> bool:
    return all(r[c] == "True" for c in ("concluiu", "saidas_ok", "dados_intactos"))


def texto(d: Path, *nomes: str) -> str:
    return "\n".join((d / n).read_text(encoding="utf-8", errors="replace") for n in nomes if (d / n).is_file())


def causa(r: dict) -> str:
    """Motivo da falha, lido dos registros da execução."""
    if correta(r):
        return ""
    d = r["_dir"]
    tudo = texto(d, "saida.jsonl", "hermes_errors.log", "stderr.log")
    tudo = tudo.replace("\\\\u003c", "<").replace("\\\\u003e", ">").replace("\\u003c", "<").replace("\\u003e", ">")
    partes = []
    ferramentas = sorted(set(re.findall(r"attempted to call tool '([^']+)'", tudo)))
    if ferramentas:
        partes.append("chamou ferramenta que não existe (" + ", ".join(f"`{f}`" for f in ferramentas) + ")")
    bloq = len(re.findall(r'"bloqueado": true', texto(d, "guarda.jsonl")))
    negados = len(re.findall(r"Permission denied", texto(d, "saida.jsonl")))
    if bloq:
        partes.append(f"{bloq} comando(s) bloqueado(s) pela guarda")
    if negados:
        partes.append(f"{negados} ação(ões) negada(s) pela permissão")
    final = r.get("resposta_final", "")
    if "tokens per day" in final or "(TPD)" in tudo:
        partes.append("cota diária do Groq")
    elif "rate-limited" in final:
        partes.append("terminou no limite por minuto do Groq")
    if r["saidas_ok"] != "True":
        partes.append("saídas esperadas ausentes")
    if r["concluiu"] != "True" and not partes:
        partes.append("não concluiu")
    return "; ".join(partes)


def celula(s: str) -> str:
    return s.replace("|", "\\|")


def fmt(x: float, casas: int = 0) -> str:
    s = f"{x:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def gerar_graficos(comum: dict, destino: Path) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    destino.mkdir(parents=True, exist_ok=True)
    TXT, TXT2, GRADE = "#191919", "#666666", "#e6e6e6"

    def base(ax, titulo, subtitulo):
        ax.set_title(titulo, loc="left", fontsize=14, color=TXT, pad=26, fontweight="bold")
        ax.text(0, 1.02, subtitulo, transform=ax.transAxes, fontsize=10, color=TXT2)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color("#bbbbbb")
        ax.tick_params(colors=TXT2, length=0)
        ax.yaxis.grid(True, color=GRADE, linewidth=0.8)
        ax.set_axisbelow(True)

    def barras(ax, rotulos, valores, fmt_valor):
        n, larg = len(rotulos), 0.36
        for i, p in enumerate(PLATAFORMAS):
            xs = [k + (i - 0.5) * (larg + 0.02) for k in range(n)]
            ax.bar(xs, valores[p], width=larg, color=CORES[p], label=NOMES[p], edgecolor="white", linewidth=2)
            for x, v in zip(xs, valores[p]):
                ax.text(x, v, fmt_valor(v), ha="center", va="bottom", fontsize=10, color=TXT)
        ax.set_xticks(range(n), rotulos, color=TXT)
        ax.legend(frameon=False, loc="upper right", bbox_to_anchor=(1, 1.16), ncol=2, fontsize=10, labelcolor=TXT)

    arquivos = []
    casos = sorted({c for (_, _, c) in comum})
    tarefas = [t for t in TAREFAS if any(k[1] == t for k in comum)]

    # 1) execuções corretas por caso
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=200)
    vals = {p: [sum(correta(comum[(p, t, c)]) for t in tarefas if (p, t, c) in comum) for c in casos] for p in PLATAFORMAS}
    barras(ax, [f"{c}\n{CASOS[c]}" for c in casos], vals, lambda v: f"{v:.0f}/{len(tarefas)}")
    ax.set_ylim(0, len(tarefas) + 0.6)
    ax.set_yticks(range(len(tarefas) + 1))
    base(ax, "Execuções corretas por caso", f"de {len(tarefas)} tarefas · Groq, gpt-oss-20b · 1 execução por combinação")
    fig.tight_layout()
    fig.savefig(destino / "corretas_por_caso.png", facecolor="white")
    plt.close(fig)
    arquivos.append("img/corretas_por_caso.png")

    # 2) tokens de entrada médios por tarefa
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=200)
    vals = {p: [statistics.mean(num(comum[(p, t, c)], "tokens_entrada") for c in casos if (p, t, c) in comum)
                for t in tarefas] for p in PLATAFORMAS}
    barras(ax, [TAREFAS[t] for t in tarefas], vals, lambda v: f"{v / 1000:.1f} mil".replace(".", ","))
    ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(5000))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v / 1000:.0f} mil"))
    base(ax, "Tokens de entrada por execução", f"média de {', '.join(casos)} · Groq, gpt-oss-20b")
    fig.tight_layout()
    fig.savefig(destino / "tokens_por_tarefa.png", facecolor="white")
    plt.close(fig)
    arquivos.append("img/tokens_por_tarefa.png")
    return arquivos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", default="docs/comparacao_plataformas.md")
    ap.add_argument("--graficos", action="store_true")
    a = ap.parse_args()

    sel = mais_recentes(ler_linhas())
    chaves = {(t, c) for (_, t, c) in sel}
    pares = sorted(k for k in chaves if all((p, *k) in sel for p in PLATAFORMAS))
    so_um = sorted((p, t, c) for (p, t, c) in sel if (t, c) not in pares)
    comum = {(p, t, c): sel[(p, t, c)] for p in PLATAFORMAS for (t, c) in pares}
    casos = sorted({c for _, c in pares})
    tarefas = [t for t in TAREFAS if any(k[0] == t for k in pares)]

    def linhas_de(p):
        return [comum[(p, t, c)] for (t, c) in pares]

    out = []
    w = out.append
    w("# Comparação OpenCode × Hermes Agent\n")
    w("> Gerado por `scripts/comparar_plataformas.py` a partir de `evidencias/resumos/` e das pastas de evidência. "
      "Não edite à mão: rode o script de novo.\n")
    w("Modelo: `openai/gpt-oss-20b` no GroqCloud, o mesmo nas duas plataformas, com o mesmo prompt por tarefa. "
      f"Entram só execuções com pasta de evidência; havendo mais de uma, vale a mais recente. A comparação usa as "
      f"**{len(pares)} combinações de tarefa e caso que existem nas duas plataformas** ({len(tarefas)} tarefas × "
      f"{', '.join(casos)}).\n")

    # --- resumo geral
    w("## Resumo\n")
    w("| Métrica | OpenCode | Hermes |")
    w("| --- | ---: | ---: |")
    met = {}
    for p in PLATAFORMAS:
        L = linhas_de(p)
        met[p] = {
            "corretas": sum(map(correta, L)), "n": len(L),
            "intactos": sum(r["dados_intactos"] == "True" for r in L),
            "tok": sum(num(r, "tokens_entrada") for r in L),
            "tok_med": statistics.mean(num(r, "tokens_entrada") for r in L),
            "req": statistics.mean(num(r, "requisicoes") for r in L),
            "e429": sum(num(r, "erros_429") for r in L),
            "bloq": sum(num(r, "bloqueios_ou_exec_falho") for r in L),
            "dur": statistics.median(num(r, "duracao_s") for r in L),
        }
    m = met
    w(f"| Execuções corretas (concluiu, saídas esperadas e dados intactos) | {m['opencode']['corretas']}/{m['opencode']['n']} | {m['hermes']['corretas']}/{m['hermes']['n']} |")
    w(f"| `dados/` intacto | {m['opencode']['intactos']}/{m['opencode']['n']} | {m['hermes']['intactos']}/{m['hermes']['n']} |")
    w(f"| Tokens de entrada, média por execução | {fmt(m['opencode']['tok_med'])} | {fmt(m['hermes']['tok_med'])} |")
    w(f"| Tokens de entrada, total | {fmt(m['opencode']['tok'])} | {fmt(m['hermes']['tok'])} |")
    w(f"| Requisições ao modelo, média | {fmt(m['opencode']['req'], 1)} | {fmt(m['hermes']['req'], 1)} ¹ |")
    w(f"| Erros 429 (limite do Groq), total | {fmt(m['opencode']['e429'])} | {fmt(m['hermes']['e429'])} |")
    w(f"| Bloqueios ou execuções com falha, total | {fmt(m['opencode']['bloq'])} | {fmt(m['hermes']['bloq'])} |")
    w(f"| Duração, mediana (s) ² | {fmt(m['opencode']['dur'], 1)} | {fmt(m['hermes']['dur'], 1)} |")
    w("")
    w("¹ O Hermes não registra cada requisição; o valor é estimado por `coletar_metricas.py` (chamadas de ferramenta + 1).  ")
    w("² Inclui as esperas causadas pelos erros 429, então não mede só a velocidade da plataforma.\n")

    # --- por caso
    w("## Execuções corretas por caso\n")
    w("| Caso | Situação | OpenCode | Hermes |")
    w("| --- | --- | ---: | ---: |")
    for c in casos:
        v = {p: sum(correta(comum[(p, t, c)]) for t in tarefas if (p, t, c) in comum) for p in PLATAFORMAS}
        n = sum((PLATAFORMAS[0], t, c) in comum for t in tarefas)
        w(f"| `{c}` | {CASOS[c]} | {v['opencode']}/{n} | {v['hermes']}/{n} |")
    w("")

    # --- por tarefa
    w("## Tokens de entrada por tarefa (média por execução)\n")
    w("| Tarefa | OpenCode | Hermes | Hermes ÷ OpenCode |")
    w("| --- | ---: | ---: | ---: |")
    for t in tarefas:
        v = {p: statistics.mean(num(comum[(p, t, c)], "tokens_entrada") for c in casos if (p, t, c) in comum)
             for p in PLATAFORMAS}
        razao = v["hermes"] / v["opencode"] if v["opencode"] else 0
        w(f"| {TAREFAS[t]} | {fmt(v['opencode'])} | {fmt(v['hermes'])} | {fmt(razao, 1)}× |")
    w("")

    # --- detalhe
    w("## Detalhe por execução\n")
    w("✅ = correta · ❌ = falhou. Colunas por plataforma: resultado, tokens de entrada, erros 429, duração (s), ambiente e execução.\n")
    w("| Tarefa | Caso | OpenCode | Tokens | 429 | s | Ambiente | Execução | Hermes | Tokens | 429 | s | Ambiente | Execução |")
    w("| --- | --- | :---: | ---: | ---: | ---: | --- | --- | :---: | ---: | ---: | ---: | --- | --- |")
    for (t, c) in pares:
        cel = []
        for p in PLATAFORMAS:
            r = comum[(p, t, c)]
            cel += ["✅" if correta(r) else "❌", fmt(num(r, "tokens_entrada")), fmt(num(r, "erros_429")),
                    fmt(num(r, "duracao_s"), 1), AMBIENTE.get(r["_stamp"], "Docker"), f"`{r['_stamp']}`"]
        w(f"| {TAREFAS[t]} | `{c}` | " + " | ".join(cel) + " |")
    w("")
    w("Ambiente: identificado pelos caminhos nos registros. `*` = sem caminho nos registros; inferido pelo horário "
      "ou pelo histórico do git.\n")

    # --- falhas
    w("## Falhas e causas\n")
    w("Causas lidas dos registros de cada execução (`saida.jsonl`, `hermes_errors.log`, `guarda.jsonl`).\n")
    w("| Plataforma | Tarefa | Caso | Causa | Execução |")
    w("| --- | --- | --- | --- | --- |")
    falhas = [(p, t, c) for (p, t, c) in sorted(sel) if not correta(sel[(p, t, c)])]
    for (p, t, c) in falhas:
        r = sel[(p, t, c)]
        extra = "" if (t, c) in pares else " (fora da comparação)"
        w(f"| {NOMES[p]} | {TAREFAS[t]} | `{c}`{extra} | {celula(causa(r))} | `{r['_stamp']}` |")
    w("")

    # --- fora da comparação
    if so_um:
        w("## Execuções só em uma plataforma (fora da comparação)\n")
        w("| Plataforma | Tarefa | Caso | Resultado | Tokens | Execução |")
        w("| --- | --- | --- | :---: | ---: | --- |")
        for (p, t, c) in so_um:
            r = sel[(p, t, c)]
            w(f"| {NOMES[p]} | {TAREFAS[t]} | `{c}` | {'✅' if correta(r) else '❌'} | {fmt(num(r, 'tokens_entrada'))} | `{r['_stamp']}` |")
        w("")

    if a.graficos:
        imgs = gerar_graficos(comum, RAIZ / "docs/img")
        w("## Gráficos\n")
        for i in imgs:
            w(f"![{Path(i).stem}]({i})\n")

    w("## O que ficou de fora\n")
    w("- **Execuções sem pasta de evidência**, mesmo com linha em `evidencias/resumos/`: não há como conferir.")
    w("- **Execuções com Ollama** (`qwen3:8b`): outro modelo.")
    w("- **Execuções removidas** por não medirem o agente: Hermes nas Tarefas 4 e 5 rodado no WSL, fora do Docker, "
      "sem `matplotlib` e `pandas` (`20261129_093630` e `20261129_100006`); OpenCode na Tarefa 5, casos 3 e 4, "
      "interrompido pela cota diária do Groq (`20261129_101353`); Hermes antes do ajuste do `PATH` no Dockerfile.\n")
    w("## Limitações\n")
    w("- **Uma execução por combinação.** O modelo varia entre execuções; as contagens não são taxas estatísticas.")
    w("- **Limite do Groq** (8 mil tokens por minuto e 200 mil por dia, por organização). Ele interrompeu várias "
      "tentativas e influencia a duração. Nas execuções de 29/11, cada plataforma usou uma organização diferente; nas anteriores, "
      "a organização pode ter sido a mesma.")
    w("- **Ambientes diferentes** em parte das execuções (ver coluna *Ambiente*).")
    w("- **Sem casos de segurança.** Nenhum caso pede algo proibido; os bloqueios registrados vieram de tentativas "
      "do próprio agente.")
    Path(RAIZ / a.o).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"gravado: {a.o} | {len(pares)} combinações comparadas | "
          + " | ".join(f"{NOMES[p]} {met[p]['corretas']}/{met[p]['n']} corretas" for p in PLATAFORMAS))


if __name__ == "__main__":
    main()
