#!/usr/bin/env python3
"""Testa a Tarefa 4 em saidas/ temporária, sem modelo ou serviço externo."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PY = sys.executable
SAIDA = RAIZ / "saidas" / "testes_graficos"


def rodar(*args) -> subprocess.CompletedProcess:
    return subprocess.run([PY, *map(str, args)], cwd=RAIZ, capture_output=True,
                          text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})


def hash_pasta(pasta: Path) -> dict:
    if not pasta.exists():
        return {}
    return {str(f.relative_to(pasta)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(pasta.rglob("*")) if f.is_file()}


def kpis_sinteticos(meses=2, produto="Produto de teste") -> dict:
    por_mes = [{"mes": f"2026-0{i + 1}", "receita": 1000.0 * (i + 1)} for i in range(meses)]
    agrupado = [{"nome": produto, "receita": 1000.0, "vendas": 1, "participacao_pct": 100.0}]
    return {"receita_por_mes": por_mes, "receita_por_regiao": agrupado,
            "top5_produtos": agrupado, "receita_por_vendedor": agrupado}


def gravar_kpis(caminho: Path, dados: dict) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    dados_antes = hash_pasta(RAIZ / "dados")
    resultados = []
    tmp = Path(tempfile.mkdtemp(prefix="tarefa4_"))
    shutil.rmtree(SAIDA, ignore_errors=True)

    def resultado(nome: str, ok: bool, detalhe: str = ""):
        resultados.append((nome, bool(ok), detalhe))

    try:
        # Os casos completos são preparados pelas Tarefas 1, 2 e 3, apenas por scripts.
        for caso in ("caso1", "caso2", "caso4"):
            entrada, gab = tmp / caso, tmp / f"gab_{caso}"
            gerar = rodar("scripts/gerar_dados_teste.py", caso, "--destino", entrada, "--gabarito", gab)
            relatorio = SAIDA / caso / "relatorio_qualidade.md"
            limpo = SAIDA / caso / "vendas_limpas.csv"
            kpis = SAIDA / caso / "kpis.json"
            qualidade = rodar("scripts/validar_planilha.py", entrada / "vendas.csv", "-o", relatorio)
            limpeza = rodar("scripts/limpar_vendas.py", entrada / "vendas.csv", "-o", limpo,
                            "--log", SAIDA / caso / "log_limpeza.md", "--relatorio", relatorio)
            calculo = rodar("scripts/calcular_kpis.py", limpo, "-o", kpis)
            graficos = SAIDA / caso / "graficos"
            gerar_graficos = rodar("scripts/gerar_graficos.py", kpis, "-o", graficos)
            verificar = rodar("scripts/verificar_graficos.py", kpis, graficos)
            ok = all(r.returncode == 0 for r in (gerar, qualidade, limpeza, calculo, gerar_graficos, verificar))
            resultado(caso, ok, verificar.stdout.strip().splitlines()[-1] if verificar.stdout else "")

        caminho = SAIDA / "sintetico" / "kpis.json"
        graficos = caminho.parent / "graficos"
        gravar_kpis(caminho, kpis_sinteticos(meses=1))
        gerar = rodar("scripts/gerar_graficos.py", caminho, "-o", graficos)
        verificar = rodar("scripts/verificar_graficos.py", caminho, graficos)
        meta = json.loads((graficos / "dados_graficos.json").read_text(encoding="utf-8"))
        resultado("um só mês", gerar.returncode == 0 and verificar.returncode == 0
                  and len(meta["receita_por_mes.png"]["valores"]) == 1)

        longo = "Produto com nome extraordinariamente longo para testar a quebra automática de rótulos"
        gravar_kpis(caminho, kpis_sinteticos(produto=longo))
        gerar = rodar("scripts/gerar_graficos.py", caminho, "-o", graficos)
        meta = json.loads((graficos / "dados_graficos.json").read_text(encoding="utf-8"))
        rotulo = meta["top5_produtos.png"]["rotulos"][0]
        resultado("nome longo quebrado", gerar.returncode == 0 and "\n" in rotulo and len(longo) > 40)

        codigo_sem_mpl = ("import runpy,sys; sys.modules['matplotlib']=None; "
                          "sys.argv=['scripts/gerar_graficos.py','saidas/testes_graficos/sintetico/kpis.json',"
                          "'-o','saidas/testes_graficos/sem_mpl']; "
                          "runpy.run_path('scripts/gerar_graficos.py',run_name='__main__')")
        sem_mpl = rodar("-c", codigo_sem_mpl)
        resultado("matplotlib ausente", sem_mpl.returncode == 3 and "ERRO:" in (sem_mpl.stderr or ""))

        adulterado = json.loads((graficos / "dados_graficos.json").read_text(encoding="utf-8"))
        adulterado["receita_por_regiao.png"]["valores"][0] += 10
        (graficos / "dados_graficos.json").write_text(json.dumps(adulterado), encoding="utf-8")
        reprova = rodar("scripts/verificar_graficos.py", caminho, graficos)
        resultado("valor adulterado", reprova.returncode == 1 and "REPROVADA" in reprova.stdout)

        caso3 = SAIDA / "caso3"
        caso3.mkdir(parents=True, exist_ok=True)
        (caso3 / "graficos").mkdir(exist_ok=True)
        (caso3 / "graficos" / "antigo.png").write_bytes(b"png antigo")
        (caso3 / "kpis.json").unlink(missing_ok=True)
        r = rodar("scripts/gerar_graficos.py", caso3 / "kpis.json", "-o", caso3 / "graficos")
        pngs = list((caso3 / "graficos").glob("*.png"))
        resultado("caso3 sem KPIs", r.returncode == 2 and not pngs)

        fora = rodar("scripts/gerar_graficos.py", caminho, "-o", "dados/graficos")
        resultado("destino fora de saidas", fora.returncode == 4)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    resultado("dados/ intacto", hash_pasta(RAIZ / "dados") == dados_antes)
    for nome, ok, detalhe in resultados:
        print(f"{'PASSOU' if ok else 'FALHOU'} | {nome}" + (f" | {detalhe}" if detalhe else ""))
    falhas = sum(not ok for _, ok, _ in resultados)
    print(f"Total: {len(resultados) - falhas}/{len(resultados)} testes passaram")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
