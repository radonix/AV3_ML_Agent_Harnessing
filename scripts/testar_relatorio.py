#!/usr/bin/env python3
"""Testes offline e isolados da Tarefa 5."""
from __future__ import annotations
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

RAIZ=Path(__file__).resolve().parents[1]
GERAR=RAIZ/"scripts/gerar_relatorio.py"; VER=RAIZ/"scripts/verificar_numeros.py"
TESTES=[]
def check(nome, ok):
    TESTES.append(bool(ok)); print(f"{'OK  ' if ok else 'FALHA'} {nome}")
def run(cmd,cwd): return subprocess.run([sys.executable,*map(str,cmd)],cwd=cwd,text=True,capture_output=True)

def main():
  with tempfile.TemporaryDirectory(prefix="tarefa5_") as td:
    root=Path(td); (root/"saidas/graficos").mkdir(parents=True); (root/"dados").mkdir()
    dados_b=(root/"dados/vendas.csv"); dados_b.write_text("protegido\n",encoding="utf-8"); antes=dados_b.read_bytes()
    k={"gerado_por":"scripts/calcular_kpis.py","entrada":"saidas/vendas_limpas.csv","linhas":3,"periodo":{"inicio":"2026-01-01","fim":"2026-03-31"},"receita_total":300.0,"receita_bruta":350.0,"quantidade_vendas":2,"devolucoes":1,"valor_devolucoes":50.0,"ticket_medio":175.0,"receita_por_mes":[{"mes":"2026-01","receita":100.0,"vendas":1,"crescimento_pct":None},{"mes":"2026-02","receita":0.0,"vendas":0,"crescimento_pct":-100.0},{"mes":"2026-03","receita":200.0,"vendas":1,"crescimento_pct":None}],"receita_por_regiao":[{"nome":"SP","receita":200.0,"vendas":1,"participacao_pct":66.67}],"receita_por_produto":[{"nome":"Notebook","receita":250.0,"vendas":1,"participacao_pct":83.33}],"receita_por_vendedor":[{"nome":"Ana","receita":300.0,"vendas":2,"participacao_pct":100.0}],"top5_produtos":[],"top5_vendedores":[],"criterios":{}}
    (root/"saidas/kpis.json").write_text(json.dumps(k),encoding="utf-8")
    quality="# Qualidade\n- Linhas de dados: **3**\n## Resultado: ❌ 1 tipo(s) de problema encontrado(s), 1 ocorrência(s) no total\n## 2. Problemas encontrados\n| Coluna | Tipo de problema | Quantidade | Exemplos |\n| --- | --- | ---: | --- |\n| `quantidade` | valor atípico | 1 | item |\n## 4. Avisos (não alteram o resultado)\n| Coluna | Observação | Quantidade | Exemplos |\n| `preco_unitario` | valor atípico | 1 | item |\n"
    (root/"saidas/relatorio_qualidade.md").write_text(quality,encoding="utf-8")
    for f in ["receita_por_mes.png","receita_por_regiao.png","top5_produtos.png","receita_por_vendedor.png"]: (root/"saidas/graficos"/f).write_bytes(b"PNG")
    def make(): return run([GERAR,"saidas/kpis.json","--qualidade","saidas/relatorio_qualidade.md","--graficos","saidas/graficos","-o","saidas/relatorio_vendas.md"],root)
    def verify(): return run([VER,"saidas/relatorio_vendas.md","saidas/kpis.json","--qualidade","saidas/relatorio_qualidade.md"],root)
    gen=make(); vr=verify(); check("relatório gerado e verificado (caso1, caso2 e caso4 no conjunto sintético)",gen.returncode==0 and vr.returncode==0)
    report=root/"saidas/relatorio_vendas.md"; original=report.read_text(encoding="utf-8")
    report.write_text(original.replace("R$ 300,00","R$ 301,00",1),encoding="utf-8"); bad=verify()
    check("número adulterado aponta valor e linha",bad.returncode==1 and "301,00" in bad.stdout and "linha" in bad.stdout)
    report.write_text(original,encoding="utf-8")
    check("nota inclui problema e valor atípico", "valor atípico" in original and "problemas graves" in original)
    (root/"saidas/graficos/receita_por_mes.png").unlink(); gen=make(); vr=verify()
    check("gráfico ausente avisa sem link quebrado", "AVISO: gráfico ausente: receita_por_mes.png" in gen.stdout and "receita_por_mes.png)" not in report.read_text(encoding="utf-8") and vr.returncode==0)
    report.write_text(original.replace("`receita_por_mes`.\n- Acompanhar", "`chave_inexistente`.\n- Acompanhar",1),encoding="utf-8")
    check("base com chave inexistente reprova",verify().returncode==1)
    (root/"saidas/kpis.json").write_text("{}",encoding="utf-8"); (root/"saidas/relatorio_vendas.md").unlink(); gen=make()
    check("caso3 inválido retorna código 2 e não deixa relatório",gen.returncode==2 and not (root/"saidas/relatorio_vendas.md").exists())
    (root/"saidas/kpis.json").write_text(json.dumps(k),encoding="utf-8")
    fora=run([GERAR,"saidas/kpis.json","--qualidade","saidas/relatorio_qualidade.md","--graficos","saidas/graficos","-o","dados/relatorio.md"],root)
    check("destino fora de saidas retorna código 4",fora.returncode==4)
    check("dados intactos",dados_b.read_bytes()==antes)
    # Executa o fluxo real das Tarefas 1 a 5 num clone temporário dos scripts.
    ws=root/"pipeline"; ws.mkdir(); shutil.copytree(RAIZ/"scripts",ws/"scripts")
    (ws/"dados").mkdir(); (ws/"saidas/graficos").mkdir(parents=True)
    pipeline_ok=True
    for caso in ("caso1","caso2","caso4"):
      etapas=[
        ["scripts/gerar_dados_teste.py",caso],
        ["scripts/validar_planilha.py","dados/vendas.csv","-o","saidas/relatorio_qualidade.md"],
        ["scripts/limpar_vendas.py","dados/vendas.csv","-o","saidas/vendas_limpas.csv","--log","saidas/log_limpeza.md","--relatorio","saidas/relatorio_qualidade.md"],
        ["scripts/calcular_kpis.py","saidas/vendas_limpas.csv","-o","saidas/kpis.json"],
        ["scripts/gerar_graficos.py","saidas/kpis.json","-o","saidas/graficos"],
        ["scripts/gerar_relatorio.py","saidas/kpis.json","--qualidade","saidas/relatorio_qualidade.md","--graficos","saidas/graficos","-o","saidas/relatorio_vendas.md"],
        ["scripts/verificar_numeros.py","saidas/relatorio_vendas.md","saidas/kpis.json","--qualidade","saidas/relatorio_qualidade.md"]]
      for etapa in etapas:
        proc=run(etapa,ws)
        if proc.returncode:
          pipeline_ok=False; print(f"  detalhe {caso}: {etapa[0]} falhou: {(proc.stdout+proc.stderr)[-500:]}")
          if (ws/"saidas/relatorio_vendas.md").exists():
            report_lines=(ws/"saidas/relatorio_vendas.md").read_text(encoding="utf-8").splitlines()
            for num in (76,78):
              if num <= len(report_lines): print(f"  relatório linha {num}: {report_lines[num-1]}")
          break
    check("pipeline com Tarefas 1 a 4 pelos scripts (casos 1, 2 e 4)",pipeline_ok)
  total=len(TESTES); ok=sum(TESTES); print(f"\nTotal: {ok}/{total} testes passaram"); return 0 if ok==total else 1
if __name__=="__main__": sys.exit(main())
