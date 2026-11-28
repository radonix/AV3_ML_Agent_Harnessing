#!/usr/bin/env python3
"""Gera os quatro gráficos da Tarefa 4 a partir de saidas/kpis.json.

Uso: python3 scripts/gerar_graficos.py saidas/kpis.json -o saidas/graficos

Códigos de saída: 0 sucesso; 2 entrada inválida; 3 matplotlib ausente;
4 destino recusado.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import textwrap
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA_SAIDAS = (RAIZ / "saidas").resolve()


def limpar_pngs(pasta: Path) -> None:
    if pasta.exists() and pasta.is_dir():
        for arquivo in pasta.glob("*.png"):
            try:
                arquivo.unlink()
            except OSError:
                pass
        (pasta / "dados_graficos.json").unlink(missing_ok=True)


def destino_seguro(pasta: Path) -> bool:
    try:
        destino = pasta.resolve()
        return destino != PASTA_SAIDAS and PASTA_SAIDAS in destino.parents
    except OSError:
        return False


def ler_kpis(caminho: Path) -> dict:
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    if not isinstance(dados, dict):
        raise ValueError("raiz de kpis.json precisa ser um objeto")
    for chave in ("receita_por_mes", "receita_por_regiao", "top5_produtos", "receita_por_vendedor"):
        if not isinstance(dados.get(chave), list) or not dados[chave]:
            raise ValueError(f"lista obrigatória ausente ou vazia: {chave}")
    for chave, item_chave, valor_chave in (
        ("receita_por_mes", "mes", "receita"), ("receita_por_regiao", "nome", "receita"),
        ("top5_produtos", "nome", "receita"), ("receita_por_vendedor", "nome", "receita"),
    ):
        for item in dados[chave]:
            valor = item.get(valor_chave) if isinstance(item, dict) else None
            if not isinstance(item, dict) or item_chave not in item or not isinstance(valor, (int, float)) or not math.isfinite(valor):
                raise ValueError(f"valor inválido em {chave}")
    return dados


def moeda(valor: float) -> str:
    sinal = "−" if valor < 0 else ""
    absoluto = abs(valor)
    if absoluto >= 1_000_000:
        return f"{sinal}R$ {absoluto / 1_000_000:.2f} mi".replace(".", ",")
    if absoluto >= 1_000:
        return f"{sinal}R$ {absoluto / 1_000:.0f} mil"
    return f"{sinal}R$ {absoluto:.2f}".replace(".", ",")


def valor_eixo(ax, horizontal: bool = False) -> float:
    limite = ax.get_xlim()[0] if horizontal else ax.get_ylim()[0]
    return float(limite)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("entrada", nargs="?", type=Path, default=Path("saidas/kpis.json"))
    ap.add_argument("-o", "--saida", type=Path, default=Path("saidas/graficos"))
    args = ap.parse_args(argv)
    if not destino_seguro(args.saida):
        print("ERRO: destino recusado: só é permitido gravar dentro de saidas/", file=sys.stderr)
        return 4
    try:
        entrada_resolvida = args.entrada.resolve()
        if PASTA_SAIDAS not in entrada_resolvida.parents:
            raise ValueError("só é permitido ler arquivos de saidas/")
    except (OSError, ValueError) as exc:
        limpar_pngs(args.saida)
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2
    try:
        import matplotlib
    except ImportError:
        print("ERRO: matplotlib não está instalado. Rode 'uv sync'", file=sys.stderr)
        return 3
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    try:
        dados = ler_kpis(args.entrada)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        limpar_pngs(args.saida)
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2

    args.saida.mkdir(parents=True, exist_ok=True)
    limpar_pngs(args.saida)
    moeda_eixo = FuncFormatter(lambda valor, _pos: moeda(valor))
    definicoes = []

    meses = dados["receita_por_mes"]
    fig, ax = plt.subplots(figsize=(10, 5.7), dpi=100)
    linha, = ax.plot([x["mes"] for x in meses], [x["receita"] for x in meses], marker="o")
    ax.set(title="Receita por mês", xlabel="Mês", ylabel="Receita (R$)")
    ax.yaxis.set_major_formatter(moeda_eixo)
    ax.set_ylim(bottom=min(0, min(linha.get_ydata())))
    ax.grid(axis="y", alpha=.25)
    fig.autofmt_xdate(rotation=35)
    fig.tight_layout()
    fig.savefig(args.saida / "receita_por_mes.png")
    definicoes.append(("receita_por_mes.png", "linha", ax, [linha.get_xdata().tolist(), linha.get_ydata().tolist()], False))
    plt.close(fig)

    for arquivo, titulo, chave, nome_eixo in (
        ("receita_por_regiao.png", "Receita por região", "receita_por_regiao", "Região"),
        ("receita_por_vendedor.png", "Receita por vendedor", "receita_por_vendedor", "Vendedor"),
    ):
        itens = dados[chave]
        fig, ax = plt.subplots(figsize=(10, 5.7), dpi=100)
        barras = ax.bar([x["nome"] for x in itens], [x["receita"] for x in itens])
        ax.set(title=titulo, xlabel=nome_eixo, ylabel="Receita (R$)")
        ax.yaxis.set_major_formatter(moeda_eixo)
        valores = [x["receita"] for x in itens]
        ax.set_ylim(bottom=min(0, min(valores)))
        if chave == "receita_por_vendedor" and len(itens) > 6:
            ax.tick_params(axis="x", labelrotation=45)
            for rotulo in ax.get_xticklabels():
                rotulo.set_ha("right")
        for barra, valor in zip(barras, valores):
            ax.annotate(moeda(valor), (barra.get_x() + barra.get_width() / 2, barra.get_height()),
                        xytext=(0, 4 if valor >= 0 else -12), textcoords="offset points", ha="center", fontsize=8)
        ax.grid(axis="y", alpha=.25)
        fig.tight_layout()
        fig.savefig(args.saida / arquivo)
        definicoes.append((arquivo, "barras_verticais", ax,
                           [[b.get_x() + b.get_width() / 2 for b in barras], [b.get_height() for b in barras]], False))
        plt.close(fig)

    produtos = dados["top5_produtos"]
    rotulos = ["\n".join(textwrap.wrap(str(x["nome"]), width=24)) for x in produtos]
    fig, ax = plt.subplots(figsize=(10, 5.7), dpi=100)
    barras = ax.barh(rotulos, [x["receita"] for x in produtos])
    ax.invert_yaxis()
    ax.set(title="Top 5 produtos por receita", xlabel="Receita (R$)", ylabel="Produto")
    ax.xaxis.set_major_formatter(moeda_eixo)
    valores = [x["receita"] for x in produtos]
    ax.set_xlim(left=min(0, min(valores)))
    for barra, valor in zip(barras, valores):
        ax.annotate(moeda(valor), (barra.get_width(), barra.get_y() + barra.get_height() / 2),
                    xytext=(4 if valor >= 0 else -4, 0), textcoords="offset points",
                    ha="left" if valor >= 0 else "right", va="center", fontsize=8)
    ax.grid(axis="x", alpha=.25)
    fig.tight_layout()
    fig.savefig(args.saida / "top5_produtos.png")
    definicoes.append(("top5_produtos.png", "barras_horizontais", ax,
                       [[b.get_width() for b in barras], [b.get_height() for b in barras]], True))
    plt.close(fig)

    desenhados = {}
    for arquivo, tipo, ax, geometria, horizontal in definicoes:
        titulo = ax.get_title()
        xrot = ax.get_xlabel()
        yrot = ax.get_ylabel()
        if tipo == "linha":
            valores_desenhados = geometria[1]
            rotulos_desenhados = geometria[0]
        elif horizontal:
            valores_desenhados = [float(x) for x in geometria[0]]
            rotulos_desenhados = [t.get_text() for t in ax.get_yticklabels()]
        else:
            valores_desenhados = [float(x) for x in geometria[1]]
            rotulos_desenhados = [t.get_text() for t in ax.get_xticklabels()]
        registro = {"tipo": tipo, "titulo": titulo, "eixo_x": xrot, "eixo_y": yrot,
                    "rotulos": rotulos_desenhados, "valores": valores_desenhados,
                    "limite_inferior_valor": valor_eixo(ax, horizontal)}
        if tipo == "linha":
            registro["ydata"] = [float(x) for x in ax.lines[0].get_ydata()]
        else:
            barras_desenhadas = ax.patches
            registro["larguras_barras"] = [float(b.get_width()) for b in barras_desenhadas]
            registro["alturas_barras"] = [float(b.get_height()) for b in barras_desenhadas]
        desenhados[arquivo] = registro
    (args.saida / "dados_graficos.json").write_text(json.dumps(desenhados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Gráficos: 4/4 gravados em {args.saida.as_posix()}")
    for arquivo, tipo, *_ in definicoes:
        tamanho = (args.saida / arquivo).stat().st_size / 1024
        print(f"Arquivo: {arquivo} | {tipo} | {len(desenhados[arquivo]['valores'])} valores | {tamanho:.1f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
