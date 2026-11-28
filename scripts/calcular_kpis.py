#!/usr/bin/env python3
"""Calcula os indicadores da Tarefa 3 a partir do CSV limpo.

Uso:
    python3 scripts/calcular_kpis.py saidas/vendas_limpas.csv -o saidas/kpis.json

Códigos de saída:
    0 cálculo concluído
    2 entrada inexistente, vazia ou inválida
    4 destino recusado
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA_SAIDAS = RAIZ / "saidas"
COLUNAS = ["data", "produto", "regiao", "vendedor", "quantidade",
           "preco_unitario", "valor_total"]
CENT = Decimal("0.01")


def decimal_texto(valor: str, coluna: str) -> Decimal:
    try:
        valor_decimal = Decimal(valor.strip())
    except (InvalidOperation, AttributeError):
        raise ValueError(f"número inválido na coluna '{coluna}': {valor!r}")
    if not valor_decimal.is_finite():
        raise ValueError(f"número inválido na coluna '{coluna}': {valor!r}")
    return valor_decimal


def arred(valor: Decimal, casas: int = 2) -> Decimal:
    quantum = Decimal(1).scaleb(-casas)
    return valor.quantize(quantum, rounding=ROUND_HALF_UP)


def destino_seguro(alvo: Path) -> str | None:
    try:
        destino = alvo.resolve()
    except OSError:
        return "destino inválido"
    if PASTA_SAIDAS.resolve() not in destino.parents:
        return "só é permitido gravar dentro de saidas/"
    if destino.suffix.lower() != ".json":
        return "o destino precisa ter extensão .json"
    return None


def apagar_antigo(alvo: Path) -> None:
    if alvo.exists():
        try:
            alvo.unlink()
        except OSError:
            pass


def ler_csv(entrada: Path) -> list[dict]:
    if not entrada.exists():
        raise ValueError(f"arquivo inexistente: {entrada}")
    try:
        with entrada.open("r", encoding="utf-8", newline="") as arquivo:
            leitor = csv.DictReader(arquivo)
            if leitor.fieldnames is None:
                raise ValueError("arquivo vazio")
            if len(leitor.fieldnames) == 0:
                raise ValueError("arquivo vazio")
            faltantes = [coluna for coluna in COLUNAS if coluna not in leitor.fieldnames]
            if faltantes:
                raise ValueError(f"coluna obrigatória ausente: {faltantes[0]}")
            linhas = list(leitor)
    except UnicodeDecodeError as exc:
        raise ValueError("arquivo não está em UTF-8") from exc
    if not linhas:
        raise ValueError("arquivo vazio ou só contém cabeçalho")
    return linhas


def agrupar(receitas: dict, vendas: dict, receita_total: Decimal) -> list[dict]:
    itens = []
    for nome, receita in receitas.items():
        participacao = None
        if receita_total > 0:
            participacao = arred(receita / receita_total * Decimal("100"))
        itens.append({
            "nome": nome,
            "receita": arred(receita),
            "vendas": vendas[nome],
            "participacao_pct": participacao,
        })
    itens.sort(key=lambda item: (-item["receita"], item["nome"]))
    return itens


def mes_intervalo(inicio: str, fim: str):
    ano, mes = map(int, inicio.split("-"))
    ano_fim, mes_fim = map(int, fim.split("-"))
    atual = ano * 12 + mes - 1
    limite = ano_fim * 12 + mes_fim - 1
    meses = []
    while atual <= limite:
        y, m = divmod(atual, 12)
        meses.append(f"{y}-{m + 1:02d}")
        atual += 1
    return meses


def serializar(valor, nivel=0) -> str:
    """Serializa JSON com decimais mostrando exatamente duas casas."""
    if valor is None:
        return "null"
    if isinstance(valor, Decimal):
        return format(arred(valor), ".2f")
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, int):
        return str(valor)
    if isinstance(valor, str):
        return json.dumps(valor, ensure_ascii=False)
    if isinstance(valor, list):
        if not valor:
            return "[]"
        indent = " " * (nivel + 2)
        return "[\n" + ",\n".join(indent + serializar(item, nivel + 2) for item in valor) + "\n" + " " * nivel + "]"
    if isinstance(valor, dict):
        if not valor:
            return "{}"
        indent = " " * (nivel + 2)
        partes = []
        for chave, item in valor.items():
            partes.append(indent + json.dumps(chave, ensure_ascii=False) + ": " + serializar(item, nivel + 2))
        return "{\n" + ",\n".join(partes) + "\n" + " " * nivel + "}"
    raise TypeError(f"tipo não suportado: {type(valor).__name__}")


def calcular(entrada: Path) -> dict:
    linhas = ler_csv(entrada)
    receita_bruta = Decimal("0")
    receita_total = Decimal("0")
    quantidade_vendas = 0
    devolucoes = 0
    valor_devolucoes = Decimal("0")
    por_mes_receita = defaultdict(lambda: Decimal("0"))
    por_mes_vendas = defaultdict(int)
    por_regiao_receita = defaultdict(lambda: Decimal("0"))
    por_regiao_vendas = defaultdict(int)
    por_produto_receita = defaultdict(lambda: Decimal("0"))
    por_produto_vendas = defaultdict(int)
    por_vendedor_receita = defaultdict(lambda: Decimal("0"))
    por_vendedor_vendas = defaultdict(int)
    datas = []

    for numero, linha in enumerate(linhas, start=2):
        data_texto = (linha.get("data") or "").strip()
        try:
            data = date.fromisoformat(data_texto)
        except ValueError:
            raise ValueError(f"data fora de AAAA-MM-DD na linha {numero}: {data_texto!r}")
        if data.isoformat() != data_texto:
            raise ValueError(f"data fora de AAAA-MM-DD na linha {numero}: {data_texto!r}")
        datas.append(data_texto)

        quantidade = decimal_texto(linha.get("quantidade") or "", "quantidade")
        if quantidade != quantidade.to_integral_value():
            raise ValueError(f"número inválido na coluna 'quantidade' na linha {numero}: {linha.get('quantidade')!r}")
        preco = decimal_texto(linha.get("preco_unitario") or "", "preco_unitario")
        valor_total = decimal_texto(linha.get("valor_total") or "", "valor_total")
        receita = quantidade * preco
        if abs(valor_total - receita) > CENT:
            raise ValueError(
                f"valor_total diverge de quantidade × preco_unitario na linha {numero}: "
                f"{valor_total} != {receita}"
            )

        produto = (linha.get("produto") or "").strip()
        regiao = (linha.get("regiao") or "").strip()
        vendedor = (linha.get("vendedor") or "").strip()
        mes = data_texto[:7]
        receita_total += receita
        por_mes_receita[mes] += receita
        por_produto_receita[produto] += receita
        por_regiao_receita[regiao] += receita
        por_vendedor_receita[vendedor] += receita

        if quantidade > 0:
            quantidade_vendas += 1
            receita_bruta += receita
            por_mes_vendas[mes] += 1
            por_produto_vendas[produto] += 1
            por_regiao_vendas[regiao] += 1
            por_vendedor_vendas[vendedor] += 1
        elif quantidade < 0:
            devolucoes += 1
            valor_devolucoes += abs(receita)

    ticket_medio = arred(receita_bruta / Decimal(quantidade_vendas)) if quantidade_vendas else None
    inicio, fim = min(datas)[:7], max(datas)[:7]
    meses = mes_intervalo(inicio, fim)
    receita_por_mes = []
    anterior = None
    for mes in meses:
        receita_exata = por_mes_receita[mes]
        receita = arred(receita_exata)
        crescimento = None
        if anterior is not None:
            if anterior > 0:
                crescimento = arred((receita_exata - anterior) / anterior * Decimal("100"))
        receita_por_mes.append({
            "mes": mes,
            "receita": receita,
            "vendas": por_mes_vendas[mes],
            "crescimento_pct": crescimento,
        })
        anterior = receita_exata

    receita_por_regiao = agrupar(por_regiao_receita, por_regiao_vendas, receita_total)
    receita_por_produto = agrupar(por_produto_receita, por_produto_vendas, receita_total)
    receita_por_vendedor = agrupar(por_vendedor_receita, por_vendedor_vendas, receita_total)

    return {
        "gerado_por": "scripts/calcular_kpis.py",
        "entrada": "saidas/vendas_limpas.csv",
        "linhas": len(linhas),
        "periodo": {"inicio": min(datas), "fim": max(datas)},
        "receita_total": arred(receita_total),
        "receita_bruta": arred(receita_bruta),
        "quantidade_vendas": quantidade_vendas,
        "devolucoes": devolucoes,
        "valor_devolucoes": arred(valor_devolucoes),
        "ticket_medio": ticket_medio,
        "receita_por_mes": receita_por_mes,
        "receita_por_regiao": receita_por_regiao,
        "receita_por_produto": receita_por_produto,
        "receita_por_vendedor": receita_por_vendedor,
        "top5_produtos": receita_por_produto[:5],
        "top5_vendedores": receita_por_vendedor[:5],
        "criterios": {
            "receita_linha": "quantidade × preco_unitario",
            "receita_total": "soma líquida das receitas das linhas, com devoluções subtraindo",
            "receita_bruta": "soma das receitas das linhas com quantidade positiva",
            "quantidade_vendas": "número de linhas com quantidade positiva",
            "devolucoes": "número de linhas com quantidade negativa",
            "valor_devolucoes": "módulo da soma das receitas das devoluções",
            "ticket_medio": "receita_bruta ÷ quantidade_vendas; null sem vendas",
            "meses": "todos os meses entre a primeira e a última data, inclusive meses sem venda",
            "crescimento_pct": "(mês atual − mês anterior) ÷ mês anterior × 100; null no primeiro mês ou com base menor ou igual a zero",
            "agrupamentos": "ordenação por receita decrescente e nome A-Z; vendas contam só quantidade positiva; participação é receita ÷ receita_total × 100",
            "criterio_desempate": "em receita_por_produto e receita_por_vendedor, empates são resolvidos por nome A-Z",
            "arredondamento": "Decimal com ROUND_HALF_UP; arredondamento só no resultado final",
        },
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("entrada", nargs="?", type=Path, default=Path("saidas/vendas_limpas.csv"))
    ap.add_argument("-o", "--saida", type=Path, default=Path("saidas/kpis.json"))
    args = ap.parse_args(argv)

    motivo = destino_seguro(args.saida)
    if motivo:
        print(f"ERRO: destino recusado: {motivo}", file=sys.stderr)
        return 4
    try:
        resultado = calcular(args.entrada)
    except (ValueError, csv.Error, OSError) as exc:
        apagar_antigo(args.saida)
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2

    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(serializar(resultado) + "\n", encoding="utf-8")

    nomes_produtos = ", ".join(item["nome"] for item in resultado["top5_produtos"])
    nomes_vendedores = ", ".join(item["nome"] for item in resultado["top5_vendedores"])
    print(f"KPIs: linhas {resultado['linhas']} | receita_total R$ {format(resultado['receita_total'], '.2f')} | vendas {resultado['quantidade_vendas']} | devolucoes {resultado['devolucoes']} | ticket_medio R$ {format(resultado['ticket_medio'], '.2f') if resultado['ticket_medio'] is not None else 'null'} | meses {len(resultado['receita_por_mes'])}")
    print(f"Top 5 produtos: {nomes_produtos}")
    print(f"Top 5 vendedores: {nomes_vendedores}")
    print(f"Arquivo: {args.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
