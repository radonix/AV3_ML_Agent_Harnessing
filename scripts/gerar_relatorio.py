#!/usr/bin/env python3
"""Gera um relatório executivo rastreável a partir dos KPIs e da qualidade."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SAIDAS = Path("saidas")
GRAFICOS = ["receita_por_mes.png", "receita_por_regiao.png", "top5_produtos.png", "receita_por_vendedor.png"]


def ler_relatorio_t1(caminho: Path) -> dict:
    """Extrai linhas, problemas e avisos do relatório da Tarefa 1."""
    from limpar_vendas import ler_relatorio_t1 as ler
    info = ler(caminho)
    texto = caminho.read_text(encoding="utf-8")
    info["avisos"] = []
    secao = texto.split("## 4. Avisos (não alteram o resultado)", 1)
    if len(secao) > 1:
        for linha in secao[1].split("\n## ", 1)[0].splitlines():
            m = re.match(r"^\| `(.+?)` \| (.+?) \| (\d+) \|", linha)
            if m:
                info["avisos"].append((m[1], m[2], int(m[3])))
    resultado = re.search(r"## Resultado:.*?(\d+) tipo\(s\).*?(\d+) ocorrência\(s\)", texto)
    info["total_tipos"], info["total_ocorrencias"] = (int(resultado[1]), int(resultado[2])) if resultado else (0, 0)
    return info


def seguro(destino: Path) -> bool:
    alvo = destino.resolve()
    return SAIDAS.resolve() in alvo.parents


def dinheiro(v):
    if v is None: return "não disponível"
    s = f"{float(v):,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def numero(v):
    if v is None: return "não disponível"
    if isinstance(v, int): return str(v)
    return f"{v:.2f}".replace(".", ",")


def percentual(v):
    return numero(v) + "%" if v is not None else "não disponível"


def tabela(titulos, linhas):
    return ["| " + " | ".join(titulos) + " |", "| " + " | ".join(["---"] * len(titulos)) + " |"] + ["| " + " | ".join(map(str, x)) + " |" for x in linhas]


def gerar(k, qualidade, graficos):
    p = k["periodo"]
    meses = k.get("receita_por_mes", [])
    melhor = max(meses, key=lambda x: x["receita"], default={"mes": "não disponível", "receita": None})
    lider_regiao = (k.get("receita_por_regiao") or [{"nome": "não disponível", "participacao_pct": None}])[0]
    lider_produto = (k.get("receita_por_produto") or [{"nome": "não disponível", "participacao_pct": None}])[0]
    linhas = [f"# Relatório executivo de vendas — {p['inicio']} a {p['fim']}", "",
              "Situação: AGUARDANDO APROVAÇÃO HUMANA", "", "## Resumo executivo", "",
              f"A receita total líquida foi {dinheiro(k['receita_total'])}.",
              f"Foram registradas {numero(k['quantidade_vendas'])} vendas, com ticket médio de {dinheiro(k['ticket_medio'])}.",
              f"O melhor mês foi {melhor['mes']}, com receita de {dinheiro(melhor['receita'])}.",
              f"A região líder foi {lider_regiao['nome']} ({percentual(lider_regiao['participacao_pct'])} de participação) e o produto líder foi {lider_produto['nome']} ({percentual(lider_produto['participacao_pct'])}).", "",
              "## Principais indicadores", ""]
    indicadores = [("Receita líquida", dinheiro(k["receita_total"]), "receita_total"), ("Receita bruta", dinheiro(k["receita_bruta"]), "receita_bruta"),
                   ("Vendas", numero(k["quantidade_vendas"]), "quantidade_vendas"), ("Devoluções", numero(k["devolucoes"]), "devolucoes"),
                   ("Valor das devoluções", dinheiro(k["valor_devolucoes"]), "valor_devolucoes"), ("Ticket médio", dinheiro(k["ticket_medio"]), "ticket_medio")]
    linhas += tabela(["Indicador", "Valor", "Origem"], [(a,b,f"`{c}`") for a,b,c in indicadores]) + ["", "## Análise por período, região, produto e vendedor", ""]
    linhas += ["### Receita por mês", ""] + tabela(["Mês", "Receita", "Vendas", "Crescimento"], [(m["mes"], dinheiro(m["receita"]), numero(m["vendas"]), "—" if m["crescimento_pct"] is None else numero(m["crescimento_pct"])+"%") for m in meses]) + [""]
    for title, key in [("Região", "receita_por_regiao"), ("Produto", "receita_por_produto"), ("Vendedor", "receita_por_vendedor")]:
        linhas += [f"### Receita por {title.lower()}", ""] + tabela([title, "Receita", "Vendas", "Participação"], [(x["nome"], dinheiro(x["receita"]), numero(x["vendas"]), percentual(x["participacao_pct"])) for x in k.get(key, [])[:10]]) + [""]
    avisos = []
    for f in GRAFICOS:
        if (graficos / f).is_file(): linhas.append(f"![{f.removesuffix('.png').replace('_',' ').capitalize()}](graficos/{f})")
        else:
            linhas.append(f"> Gráfico {f} não encontrado: não incluído.")
            avisos.append(f"AVISO: gráfico ausente: {f}")
    linhas += ["", "## Destaques e pontos de atenção", ""]
    quedas = [m for m in meses if m.get("crescimento_pct") is not None]
    if quedas:
        queda = min(quedas, key=lambda x: x["crescimento_pct"])
        if queda["crescimento_pct"] < 0: linhas.append(f"- Maior queda mensal: {queda['mes']} ({numero(queda['crescimento_pct'])}%). Base: `receita_por_mes`.")
    for x in k.get("receita_por_produto", []):
        if x.get("participacao_pct") is not None and x["participacao_pct"] > 40:
            linhas.append(f"- Concentração: {x['nome']} representa {numero(x['participacao_pct'])}% da receita. Base: `receita_por_produto`.")
            break
    if k.get("devolucoes", 0): linhas.append(f"- Foram registradas {numero(k['devolucoes'])} devoluções, no valor de {dinheiro(k['valor_devolucoes'])}. Base: `devolucoes`, `valor_devolucoes`.")
    if qualidade["problemas"]: linhas.append("- A qualidade identificou problemas registrados no relatório. Base: `relatorio_qualidade.md`.")
    if not linhas[-1].startswith("-"): linhas.append("- Nenhum ponto de atenção acionado pelas regras fixas.")
    linhas += ["", "## Recomendações", "",
               "- Acompanhar a evolução mensal da receita.\n  Base: `receita_por_mes`.",
               "- Acompanhar a distribuição de receita entre as regiões.\n  Base: `receita_por_regiao`.",
               "- Acompanhar a concentração de receita entre os produtos.\n  Base: `receita_por_produto`.",
               "", "## Nota sobre a qualidade dos dados", "",
               f"Linhas analisadas: {numero(qualidade['linhas'] or 0)}.",
               f"Tipos de problema: {len(qualidade['problemas'])}; ocorrências registradas: {sum(x[2] for x in qualidade['problemas'])}."]
    if qualidade["problemas"]:
        linhas += ["", "Problemas identificados:"] + [f"- {tipo}: {q} ocorrência(s) ({coluna})." for coluna,tipo,q in qualidade["problemas"]]
    linhas += ["", f"Avisos: {len(qualidade['avisos'])}."]
    linhas += [f"- {tipo}: {q} ocorrência(s) ({coluna})." for coluna,tipo,q in qualidade["avisos"]]
    if qualidade["total_tipos"] or qualidade["avisos"]:
        linhas.append("Os indicadores podem estar distorcidos por problemas graves ou valores atípicos mantidos.")
    return "\n".join(linhas) + "\n", avisos


def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument("kpis",type=Path); ap.add_argument("--qualidade",type=Path,required=True); ap.add_argument("--graficos",type=Path,required=True); ap.add_argument("-o","--saida",type=Path,required=True)
    a=ap.parse_args(argv)
    if not seguro(a.saida): print("ERRO: destino recusado; só é permitido gravar em saidas/.",file=sys.stderr); return 4
    try:
        k=json.loads(a.kpis.read_text(encoding="utf-8")); q=ler_relatorio_t1(a.qualidade)
        if not isinstance(k,dict) or not isinstance(k.get("periodo"),dict) or not q["existe"] or q["erro_entrada"]: raise ValueError("entrada incompleta ou inválida")
        if q["linhas"] is None or "## Resultado" not in a.qualidade.read_text(encoding="utf-8"): raise ValueError("relatório de qualidade sem estrutura válida")
        text, avisos=gerar(k,q,a.graficos)
        (SAIDAS / "aprovacao_relatorio.json").unlink(missing_ok=True)
        a.saida.parent.mkdir(parents=True,exist_ok=True); a.saida.write_text(text,encoding="utf-8")
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as e:
        a.saida.unlink(missing_ok=True); print(f"ERRO: entrada inexistente ou inválida: {e}",file=sys.stderr); return 2
    print(f"Relatório: {a.saida.as_posix()} | seções 7 | gráficos {4-len(avisos)}/4 | recomendações 3")
    for aviso in avisos: print(aviso)
    return 0
if __name__=="__main__": sys.exit(main())
