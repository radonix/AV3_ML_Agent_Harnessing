#!/usr/bin/env python3
"""Verificação independente dos KPIs da Tarefa 3.

Uso:
    python3 scripts/verificar_kpis.py saidas/vendas_limpas.csv saidas/kpis.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

TOLERANCIA = 0.01
CHAVES = [
    "gerado_por", "entrada", "linhas", "periodo", "receita_total",
    "receita_bruta", "quantidade_vendas", "devolucoes", "valor_devolucoes",
    "ticket_medio", "receita_por_mes", "receita_por_regiao",
    "receita_por_produto", "receita_por_vendedor", "top5_produtos",
    "top5_vendedores", "criterios",
]
PERIODO = ["inicio", "fim"]
MES = ["mes", "receita", "vendas", "crescimento_pct"]
AGRUPAMENTO = ["nome", "receita", "vendas", "participacao_pct"]


def arred(valor: float) -> float:
    return round(float(valor) + 1e-12, 2)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("entrada", nargs="?", type=Path, default=Path("saidas/vendas_limpas.csv"))
    ap.add_argument("kpis", nargs="?", type=Path, default=Path("saidas/kpis.json"))
    args = ap.parse_args(argv)

    verificacoes = []

    def item(ok: bool, texto: str, detalhe: str = ""):
        verificacoes.append(bool(ok))
        print(("OK    " if ok else "FALHA ") + texto + (f" ({detalhe})" if detalhe and not ok else ""))

    if not args.entrada.exists():
        item(False, "entrada existe", str(args.entrada))
        print("Verificação interrompida: entrada ausente.")
        print("Verificação: 0/1 OK — REPROVADA")
        return 1
    if not args.kpis.exists():
        item(False, "kpis existe", str(args.kpis))
        print("Verificação interrompida: kpis ausente.")
        print("Verificação: 0/1 OK — REPROVADA")
        return 1
    try:
        dados = pd.read_csv(args.entrada, dtype=str, keep_default_na=False)
        kpis = json.loads(args.kpis.read_text(encoding="utf-8"))
    except Exception as exc:
        item(False, "arquivos legíveis", f"{type(exc).__name__}: {exc}")
        print("Verificação: 0/1 OK — REPROVADA")
        return 1

    obrigatorias = ["data", "produto", "regiao", "vendedor", "quantidade", "preco_unitario", "valor_total"]
    item(all(col in dados.columns for col in obrigatorias), "1 colunas obrigatórias")

    chaves_ok = all(chave in kpis for chave in CHAVES)
    periodos_ok = isinstance(kpis.get("periodo"), dict) and all(chave in kpis["periodo"] for chave in PERIODO)
    if chaves_ok and periodos_ok:
        extra = [chave for chave in kpis if chave not in CHAVES]
        chaves_ok = chaves_ok and not extra
    item(chaves_ok and periodos_ok, "1 esquema completo")

    try:
        dados["quantidade"] = dados["quantidade"].astype(float)
        dados["preco_unitario"] = dados["preco_unitario"].astype(float)
        dados["valor_total"] = dados["valor_total"].astype(float)
    except (TypeError, ValueError):
        item(False, "números válidos")
        print("Verificação: 0/1 OK — REPROVADA")
        return 1

    receita_linhas = dados["quantidade"] * dados["preco_unitario"]
    receitas_vendas = receita_linhas[dados["quantidade"] > 0]
    receitas_devolucoes = receita_linhas[dados["quantidade"] < 0]
    receita_total = float(receita_linhas.sum())
    receita_bruta = float(receitas_vendas.sum())
    quantidade_vendas = int((dados["quantidade"] > 0).sum())
    devolucoes = int((dados["quantidade"] < 0).sum())
    valor_devolucoes = float(abs(receitas_devolucoes.sum()))
    ticket = arred(receita_bruta / quantidade_vendas) if quantidade_vendas else None

    item(kpis.get("linhas") == len(dados), "2 contagem de linhas", f"esperado {len(dados)}, obtido {kpis.get('linhas')}")
    item(kpis.get("quantidade_vendas") == quantidade_vendas, "2 quantidade de vendas",
         f"esperado {quantidade_vendas}, obtido {kpis.get('quantidade_vendas')}")
    item(kpis.get("devolucoes") == devolucoes, "2 devoluções",
         f"esperado {devolucoes}, obtido {kpis.get('devolucoes')}")
    item(abs(float(kpis.get("receita_total", float("nan"))) - receita_total) <= TOLERANCIA,
         "3 receita total", f"esperado {receita_total:.2f}, obtido {kpis.get('receita_total')}")
    item(abs(float(kpis.get("receita_bruta", float("nan"))) - receita_bruta) <= TOLERANCIA,
         "3 receita bruta", f"esperado {receita_bruta:.2f}, obtido {kpis.get('receita_bruta')}")
    item(abs(float(kpis.get("valor_devolucoes", float("nan"))) - valor_devolucoes) <= TOLERANCIA,
         "3 valor das devoluções", f"esperado {valor_devolucoes:.2f}, obtido {kpis.get('valor_devolucoes')}")
    ticket_ok = (kpis.get("ticket_medio") is None if ticket is None
                 else abs(float(kpis.get("ticket_medio", float("nan"))) - ticket) <= TOLERANCIA)
    item(ticket_ok, "3 ticket médio", f"esperado {ticket}, obtido {kpis.get('ticket_medio')}")

    datas = pd.to_datetime(dados["data"], format="%Y-%m-%d", errors="raise")
    inicio = datas.min().strftime("%Y-%m-%d")
    fim = datas.max().strftime("%Y-%m-%d")
    item(kpis["periodo"]["inicio"] == inicio and kpis["periodo"]["fim"] == fim,
         "4 período", f"esperado {inicio} a {fim}")

    meses_continuos = pd.period_range(datas.min().to_period("M"), datas.max().to_period("M"), freq="M")
    meses_esperados = [str(mes) for mes in meses_continuos]
    meses_json = kpis.get("receita_por_mes", [])
    meses_ok = [item.get("mes") for item in meses_json] == meses_esperados
    item(meses_ok, "4 meses contínuos", f"esperado {meses_esperados}, obtido {[m.get('mes') for m in meses_json]}")

    dados["mes"] = datas.dt.strftime("%Y-%m")
    por_mes = dados.assign(receita=receita_linhas).groupby("mes", sort=True)
    anterior = None
    meses_detalhe_ok = True
    for mes in meses_esperados:
        grupo = por_mes.get_group(mes) if mes in por_mes.groups else pd.DataFrame()
        receita_mes = float(grupo["receita"].sum()) if not grupo.empty else 0.0
        vendas_mes = int((grupo["quantidade"] > 0).sum()) if not grupo.empty else 0
        obtido = next((x for x in meses_json if x.get("mes") == mes), None)
        crescimento = None
        if anterior is not None and anterior > 0:
            crescimento = arred((receita_mes - anterior) / anterior * 100)
        detalhe_ok = (
            obtido is not None
            and all(chave in obtido for chave in MES)
            and abs(float(obtido["receita"]) - receita_mes) <= TOLERANCIA
            and obtido["vendas"] == vendas_mes
        )
        if obtido.get("crescimento_pct") is not None if obtido else False:
            detalhe_ok = detalhe_ok and abs(float(obtido["crescimento_pct"]) - crescimento) <= TOLERANCIA
        else:
            detalhe_ok = detalhe_ok and crescimento is None
        if not detalhe_ok:
            meses_detalhe_ok = False
        anterior = receita_mes
    item(meses_detalhe_ok, "4 receita, vendas e crescimento por mês")

    def verificar_agrupamento(chave_csv: str, chave_json: str, texto: str) -> None:
        receita_col = dados.assign(receita=receita_linhas).groupby(chave_csv, dropna=False)
        receitas = {}
        vendas = {}
        for nome, grupo in receita_col:
            receitas[str(nome)] = float(grupo["receita"].sum())
            vendas[str(nome)] = int((grupo["quantidade"] > 0).sum())
        esperado = []
        for nome, receita in receitas.items():
            participacao = None if receita_total <= 0 else arred(receita / receita_total * 100)
            esperado.append({"nome": nome, "receita": arred(receita), "vendas": vendas[nome],
                             "participacao_pct": participacao})
        esperado.sort(key=lambda x: (-x["receita"], x["nome"]))
        obtido = kpis.get(chave_json, [])
        nomes_ok = [x["nome"] for x in obtido] == [x["nome"] for x in esperado]
        if nomes_ok:
            detalhes_ok = True
            for x_esp, x_obt in zip(esperado, obtido):
                if not all(chave in x_obt for chave in AGRUPAMENTO):
                    detalhes_ok = False
                    break
                if abs(float(x_obt["receita"]) - x_esp["receita"]) > TOLERANCIA:
                    detalhes_ok = False
                if x_obt["vendas"] != x_esp["vendas"]:
                    detalhes_ok = False
                p1, p2 = x_obt["participacao_pct"], x_esp["participacao_pct"]
                if p1 is None or p2 is None:
                    detalhes_ok = detalhes_ok and p1 is None and p2 is None
                elif abs(float(p1) - float(p2)) > TOLERANCIA:
                    detalhes_ok = False
        else:
            detalhes_ok = False
        item(nomes_ok and detalhes_ok, f"5 {texto}: nomes, receita, vendas e participação")

    verificar_agrupamento("regiao", "receita_por_regiao", "regiões")
    verificar_agrupamento("produto", "receita_por_produto", "produtos")
    verificar_agrupamento("vendedor", "receita_por_vendedor", "vendedores")

    top_produtos = kpis.get("top5_produtos")
    top_vendedores = kpis.get("top5_vendedores")
    item(isinstance(top_produtos, list) and top_produtos == kpis["receita_por_produto"][:5],
         "6 top 5 produtos")
    item(isinstance(top_vendedores, list) and top_vendedores == kpis["receita_por_vendedor"][:5],
         "6 top 5 vendedores")

    soma_grupos_produto = sum(float(x["receita"]) for x in kpis["receita_por_produto"])
    item(abs(soma_grupos_produto - receita_total) <= TOLERANCIA,
         "7 somas dos produtos fecham com receita_total",
         f"esperado {receita_total:.2f}, obtido {soma_grupos_produto:.2f}")

    total, ok = len(verificacoes), sum(verificacoes)
    print(f"Verificação: {ok}/{total} OK" + ("" if ok == total else " — REPROVADA"))
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
