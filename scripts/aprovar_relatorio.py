#!/usr/bin/env python3
"""Pede aprovação humana e registra a decisão vinculada ao hash final."""
import hashlib, json, re, subprocess, sys
from datetime import datetime
from pathlib import Path

REL=Path("saidas/relatorio_vendas.md"); KPIS=Path("saidas/kpis.json"); QUAL=Path("saidas/relatorio_qualidade.md"); REG=Path("saidas/aprovacao_relatorio.json")

def main():
    if not REL.is_file(): print("ERRO: relatório ausente."); return 2
    texto=REL.read_text(encoding="utf-8")
    print("\n".join(texto.splitlines()[:5]))
    r=subprocess.run([sys.executable,"scripts/verificar_numeros.py",str(REL),str(KPIS),"--qualidade",str(QUAL)],capture_output=True,text=True)
    ultima=(r.stdout.strip().splitlines() or ["Verificação indisponível"])[-1]
    print(ultima)
    sim=input("Aprovar? [s/N] ").strip().lower()=="s"
    nome=input("Nome de quem aprova: ").strip() if sim else ""
    if not sim or not nome: print("Relatório não aprovado."); return 1
    agora=datetime.now().astimezone().isoformat(timespec="seconds")
    data=agora[:10]
    texto=re.sub(r"(?m)^Situação:.*$",f"Situação: APROVADO POR {nome} EM {data}",texto,count=1)
    REL.write_text(texto,encoding="utf-8")
    registro={"decisao":"aprovado","nome":nome,"data_hora":agora,"sha256_relatorio":hashlib.sha256(REL.read_bytes()).hexdigest()}
    REG.write_text(json.dumps(registro,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Aprovação registrada em {REG.as_posix()}.")
    return 0
if __name__=="__main__": sys.exit(main())
