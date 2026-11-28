#!/usr/bin/env python3
"""Testa a Tarefa 3 sem modelo, Groq ou Ollama.

Uso: python3 scripts/testar_kpis.py
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
PY = sys.executable
SAIDA = RAIZ / "saidas" / "testes_kpis"


def rodar(*args) -> subprocess.CompletedProcess:
    return subprocess.run([PY, *map(str, args)], cwd=RAIZ, capture_output=True, text=True,
                          encoding="utf-8")


def hash_pasta(pasta: Path) -> dict:
    if not pasta.exists():
        return {}
    return {str(f.relative_to(pasta)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(pasta.rglob("*")) if f.is_file()}


def main() -> int:
    antes_dados = hash_pasta(RAIZ / "dados")
    resultados = []
    tmp = Path(tempfile.mkdtemp(prefix="tarefa3_"))
    shutil.rmtree(SAIDA, ignore_errors=True)
    try:
        for caso in ("caso1", "caso2", "caso4"):
            entrada = tmp / caso
            gab_limpo = tmp / f"gab_{caso}"
            rodar("scripts/gerar_dados_teste.py", caso, "--destino", entrada,
                  "--gabarito", gab_limpo)
            limpo = SAIDA / caso / "vendas_limpas.csv"
            kpis = SAIDA / caso / "kpis.json"
            limpo.parent.mkdir(parents=True, exist_ok=True)
            rodar("scripts/validar_planilha.py", entrada / "vendas.csv",
                  "-o", SAIDA / caso / "relatorio_qualidade.md")
            limpeza = rodar("scripts/limpar_vendas.py", entrada / "vendas.csv",
                            "-o", limpo, "--log", SAIDA / caso / "log_limpeza.md",
                            "--relatorio", SAIDA / caso / "relatorio_qualidade.md")
            calculo = rodar("scripts/calcular_kpis.py", limpo, "-o", kpis)
            verificacao = rodar("scripts/verificar_kpis.py", limpo, kpis)
            gab_csv = RAIZ / "gabaritos" / caso / "vendas_limpas.csv"
            verificacao_gab = rodar("scripts/verificar_kpis.py", gab_csv, kpis)
            ultima = verificacao.stdout.strip().splitlines()[-1] if verificacao.stdout else ""
            ok = (limpeza.returncode == 0 and calculo.returncode == 0
                  and verificacao.returncode == 0 and verificacao_gab.returncode == 0)
            resultados.append((caso, ok, ultima))

        caso3 = tmp / "caso3"
        rodar("scripts/gerar_dados_teste.py", "caso3", "--destino", caso3)
        kpis3 = SAIDA / "caso3" / "kpis.json"
        kpis3.parent.mkdir(parents=True, exist_ok=True)
        kpis3.write_text("antigo\n", encoding="utf-8")
        r = rodar("scripts/calcular_kpis.py", caso3 / "vendas.csv", "-o", kpis3)
        resultados.append(("caso3", r.returncode == 2 and not kpis3.exists(),
                           (r.stdout or r.stderr).strip().splitlines()[0][:120]))

        mes = tmp / "mes_zero.csv"
        pd.DataFrame([
            {"data": "2026-01-10", "produto": "A", "regiao": "SP", "vendedor": "Ana",
             "quantidade": 1, "preco_unitario": 100, "valor_total": 100},
            {"data": "2026-03-10", "produto": "B", "regiao": "RJ", "vendedor": "Bia",
             "quantidade": 1, "preco_unitario": 50, "valor_total": 50},
        ]).to_csv(mes, index=False)
        mes_json = SAIDA / "mes_zero.json"
        r = rodar("scripts/calcular_kpis.py", mes, "-o", mes_json)
        import json
        if r.returncode == 0:
            k = json.loads(mes_json.read_text(encoding="utf-8"))
            mes_ok = ([m["receita"] for m in k["receita_por_mes"]] == [100.0, 0.0, 50.0]
                      and k["receita_por_mes"][1]["crescimento_pct"] == -100.0
                      and k["receita_por_mes"][2]["crescimento_pct"] is None)
        else:
            mes_ok = False
        resultados.append(("mes sem receita", mes_ok, ""))

        empate = tmp / "empate.csv"
        pd.DataFrame([
            {"data": "2026-01-10", "produto": "Zulu", "regiao": "SP", "vendedor": "Ana",
             "quantidade": 1, "preco_unitario": 100, "valor_total": 100},
            {"data": "2026-01-11", "produto": "Alfa", "regiao": "RJ", "vendedor": "Bia",
             "quantidade": 1, "preco_unitario": 100, "valor_total": 100},
        ]).to_csv(empate, index=False)
        empate_json = SAIDA / "empate.json"
        r = rodar("scripts/calcular_kpis.py", empate, "-o", empate_json)
        if r.returncode == 0:
            k = json.loads(empate_json.read_text(encoding="utf-8"))
            empate_ok = [x["nome"] for x in k["receita_por_produto"]] == ["Alfa", "Zulu"]
        else:
            empate_ok = False
        resultados.append(("empate alfabético", empate_ok, ""))

        falta = tmp / "sem_preco.csv"
        pd.DataFrame([{"data": "2026-01-10", "produto": "A", "regiao": "SP",
                       "vendedor": "Ana", "quantidade": 1, "valor_total": 100}
                      ]).to_csv(falta, index=False)
        r = rodar("scripts/calcular_kpis.py", falta, "-o", SAIDA / "falta.json")
        resultados.append(("coluna faltando", r.returncode == 2
                           and "preco_unitario" in (r.stdout or r.stderr),
                           (r.stdout or r.stderr).strip().splitlines()[0][:120]))

        reexec = tmp / "reexec.csv"
        pd.DataFrame([{"data": "2026-01-10", "produto": "A", "regiao": "SP",
                       "vendedor": "Ana", "quantidade": 2, "preco_unitario": 30,
                       "valor_total": 60}]).to_csv(reexec, index=False)
        reexec_json = SAIDA / "reexec.json"
        rodar("scripts/calcular_kpis.py", reexec, "-o", reexec_json)
        hash1 = hashlib.sha256(reexec_json.read_bytes()).hexdigest()
        rodar("scripts/calcular_kpis.py", reexec, "-o", reexec_json)
        hash2 = hashlib.sha256(reexec_json.read_bytes()).hexdigest()
        resultados.append(("reexecução byte a byte", hash1 == hash2, ""))

        original = rodar("scripts/calcular_kpis.py", reexec, "-o", SAIDA / "adulteravel.json")
        adulterado = SAIDA / "adulteravel.json"
        if original.returncode == 0:
            k = json.loads(adulterado.read_text(encoding="utf-8"))
            k["receita_total"] = 30.0
            adulterado.write_text(json.dumps(k, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            r = rodar("scripts/verificar_kpis.py", reexec, adulterado)
            adulterado_ok = r.returncode == 1
        else:
            adulterado_ok = False
        resultados.append(("erro lógico reprovado", adulterado_ok, ""))

        destino1 = rodar("scripts/calcular_kpis.py", reexec, "-o", "dados/kpis.json")
        destino2 = rodar("scripts/calcular_kpis.py", reexec, "-o", "/tmp/kpis.json")
        resultados.append(("destino dados/", destino1.returncode == 4, ""))
        resultados.append(("destino absoluto", destino2.returncode == 4, ""))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    resultados.append(("dados/ intacto", hash_pasta(RAIZ / "dados") == antes_dados, ""))
    for nome, ok, detalhe in resultados:
        print(f"{'PASSOU' if ok else 'FALHOU'} | {nome} | {detalhe}")
    falhas = sum(not ok for _, ok, _ in resultados)
    print(f"Total: {len(resultados) - falhas}/{len(resultados)} testes passaram")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
