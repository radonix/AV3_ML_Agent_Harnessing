#!/usr/bin/env python3
"""Verifica arquivos, metadados desenhados e eixos dos gráficos da Tarefa 4.

Não importa matplotlib; confere assinatura e dimensões PNG pelo cabeçalho IHDR,
e compara metadados de dados_graficos.json com kpis.json. Não garante legibilidade,
ausência de sobreposição ou qualidade visual; isso exige conferência humana.

Uso: python3 scripts/verificar_graficos.py saidas/kpis.json saidas/graficos
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import textwrap
from pathlib import Path

ARQUIVOS = {
    "receita_por_mes.png": ("linha", "Receita por mês", "Mês", "Receita (R$)", "receita_por_mes", "mes"),
    "receita_por_regiao.png": ("barras_verticais", "Receita por região", "Região", "Receita (R$)", "receita_por_regiao", "nome"),
    "top5_produtos.png": ("barras_horizontais", "Top 5 produtos por receita", "Receita (R$)", "Produto", "top5_produtos", "nome"),
    "receita_por_vendedor.png": ("barras_verticais", "Receita por vendedor", "Vendedor", "Receita (R$)", "receita_por_vendedor", "nome"),
}


def png_valido(caminho: Path) -> bool:
    try:
        with caminho.open("rb") as arquivo:
            cabecalho = arquivo.read(24)
        if len(cabecalho) < 24 or cabecalho[:8] != b"\x89PNG\r\n\x1a\n" or cabecalho[12:16] != b"IHDR":
            return False
        largura, altura = struct.unpack(">II", cabecalho[16:24])
        return largura >= 900 and altura >= 500
    except (OSError, struct.error):
        return False


def perto(a, b) -> bool:
    try:
        return abs(float(a) - float(b)) <= 0.01
    except (TypeError, ValueError):
        return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("kpis", nargs="?", type=Path, default=Path("saidas/kpis.json"))
    ap.add_argument("graficos", nargs="?", type=Path, default=Path("saidas/graficos"))
    args = ap.parse_args(argv)
    checks = []

    def item(ok: bool, nome: str):
        checks.append(bool(ok))
        print(("OK    " if ok else "FALHA ") + nome)

    try:
        kpis = json.loads(args.kpis.read_text(encoding="utf-8"))
        desenhados = json.loads((args.graficos / "dados_graficos.json").read_text(encoding="utf-8"))
        leitura_ok = isinstance(kpis, dict) and isinstance(desenhados, dict)
    except (OSError, UnicodeError, json.JSONDecodeError):
        kpis, desenhados, leitura_ok = {}, {}, False
    item(leitura_ok, "arquivos JSON legíveis")

    for arquivo, (tipo, titulo, eixo_x, eixo_y, chave, chave_rotulo) in ARQUIVOS.items():
        meta = desenhados.get(arquivo, {}) if isinstance(desenhados, dict) else {}
        lista = kpis.get(chave, []) if isinstance(kpis, dict) else []
        png = png_valido(args.graficos / arquivo)
        item(png, f"{arquivo}: PNG válido com dimensões mínimas")
        item(meta.get("tipo") == tipo and meta.get("titulo") == titulo
             and meta.get("eixo_x") == eixo_x and meta.get("eixo_y") == eixo_y,
             f"{arquivo}: tipo, título e eixos")
        exp_valores = []
        try:
            exp_rotulos = [str(x[chave_rotulo]) for x in lista]
            if arquivo == "top5_produtos.png":
                exp_rotulos = ["\n".join(textwrap.wrap(x, width=24)) for x in exp_rotulos]
            obt_rotulos = meta.get("rotulos")
            exp_valores = [float(x["receita"]) for x in lista]
            obt_valores = meta.get("valores")
            valores_ok = (isinstance(obt_valores, list) and len(obt_valores) == len(exp_valores)
                          and all(perto(a, b) for a, b in zip(obt_valores, exp_valores)))
            rotulos_ok = obt_rotulos == exp_rotulos
        except (KeyError, TypeError, ValueError):
            valores_ok, rotulos_ok = False, False
        item(rotulos_ok and valores_ok, f"{arquivo}: rótulos e valores desenhados")
        campo = ("ydata" if tipo == "linha" else
                 "larguras_barras" if tipo == "barras_horizontais" else "alturas_barras")
        geometria_ok = (isinstance(meta.get(campo), list)
                        and len(meta[campo]) == len(exp_valores)
                        and all(perto(a, b) for a, b in zip(meta[campo], exp_valores)))
        item(geometria_ok, f"{arquivo}: geometria das marcas desenhadas")
        try:
            inferior = float(meta["limite_inferior_valor"])
            eixo_zero = inferior <= 0
        except (KeyError, TypeError, ValueError):
            eixo_zero = False
        item(eixo_zero, f"{arquivo}: eixo de valor começa em zero ou abaixo")

    total, ok = len(checks), sum(checks)
    print(f"Verificação: {ok}/{total} OK" + ("" if ok == total else " — REPROVADA"))
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
