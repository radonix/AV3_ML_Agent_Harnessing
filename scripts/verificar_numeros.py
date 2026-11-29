#!/usr/bin/env python3
"""Confere rastreabilidade dos números, recomendações e imagens do relatório."""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

NUM = re.compile(r"(?<![\w/])(?:R\$\s*)?[-+]?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?%?")
ISO = re.compile(r"\b\d{4}-\d{2}(?:-\d{2})?\b")

def dec(v):
    try: return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError): return None

def flatten(obj):
    if isinstance(obj, bool) or obj is None: return []
    if isinstance(obj, (int,float,Decimal)): return [dec(obj)]
    if isinstance(obj, dict): return sum((flatten(v) for v in obj.values()), [])
    if isinstance(obj, list): return sum((flatten(v) for v in obj), [])
    return []

def tokens(line):
    line = re.sub(r"`[^`]*`", "", line)
    line = re.sub(r"!?\[[^]]*\]\([^)]*\)", "", line)
    line = ISO.sub("", line)
    line = re.sub(r"^\s*(?:#{1,6}\s*)?(?:\d+\.?\s+|[-*+]\s+)", "", line)
    out=[]
    for m in NUM.finditer(line):
        raw=m.group().replace("R$", "").replace("%", "").strip()
        if "," in raw: raw=raw.replace(".", "").replace(",", ".")
        try: out.append((m.group(), dec(raw)))
        except Exception: pass
    return out

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument("relatorio",type=Path); ap.add_argument("kpis",type=Path); ap.add_argument("--qualidade",type=Path,required=True); a=ap.parse_args(argv)
    falhas=[]; conferidos=0; x=y=0
    try:
        text=a.relatorio.read_text(encoding="utf-8"); k=json.loads(a.kpis.read_text(encoding="utf-8")); quality=a.qualidade.read_text(encoding="utf-8")
        valores=set(flatten(k)); inicio=text.find("## Nota sobre a qualidade dos dados"); qualidade_section=text[inicio:] if inicio>=0 else ""
        qvals=set()
        qualidade_secao = ""
        for cabecalho in ("## 2. Problemas encontrados", "## 4. Avisos (não alteram o resultado)"):
            parte=quality.split(cabecalho,1)
            if len(parte)>1: qualidade_secao += parte[1].split("\n## ",1)[0] + "\n"
        for line in quality.splitlines():
            if line.startswith("## Resultado:") or line.startswith("- Linhas de dados:"):
                qvals.update(v for _,v in tokens(line))
        for line in qualidade_secao.splitlines():
            if line.startswith("|"): qvals.update(v for _,v in tokens(line))
        for n,line in enumerate(text.splitlines(),1):
            em_q=inicio>=0 and n > text[:inicio].count("\n")
            for raw,v in tokens(line):
                conferidos+=1
                if v in valores: x+=1
                elif em_q and v in qvals: y+=1
                else: falhas.append(f"FALHA: número {raw} sem origem na linha {n}")
        recs=re.findall(r"(?m)^\s*- .*?(?:\n\s+Base: `([^`]+)`.*)+",text)
        # Cada bloco de recomendação deve ter uma Base que cite uma chave do JSON.
        blocos=re.split(r"(?m)^- ",text.split("## Recomendações",1)[-1].split("## ",1)[0])[1:]
        chaves=set(k)
        validas=0
        for b in blocos:
            m=re.search(r"(?m)^\s*Base: (.+)$",b)
            if m and all(key.strip(" `") in chaves for key in re.findall(r"`([^`]+)`",m[1])) and re.findall(r"`([^`]+)`",m[1]): validas+=1
        if len(blocos)!=3 or validas!=3: falhas.append("FALHA: recomendações/Base inválidas (esperadas três bases com chaves existentes)")
        for dest in re.findall(r"!\[[^]]*\]\(([^)]+)\)",text):
            if not (a.relatorio.parent / dest).is_file(): falhas.append(f"FALHA: imagem ausente: {dest}")
        if "Situação: AGUARDANDO APROVAÇÃO HUMANA" not in text and not re.search(r"Situação: APROVADO POR .+ EM ",text): falhas.append("FALHA: linha de status ausente")
        registro=Path("saidas/aprovacao_relatorio.json")
        if registro.exists():
            try: aprova=json.loads(registro.read_text(encoding="utf-8"))
            except (OSError,json.JSONDecodeError): aprova={}
            digest=hashlib.sha256(a.relatorio.read_bytes()).hexdigest()
            if aprova.get("decisao") != "aprovado" or aprova.get("sha256_relatorio") != digest:
                falhas.append("FALHA: aprovação humana ausente ou inválida para o hash atual do relatório")
    except (OSError,ValueError,json.JSONDecodeError) as e:
        print(f"FALHA: entrada ausente ou inválida: {e}"); print("Verificação: 0/0 números conferidos (kpis.json: 0, relatorio_qualidade.md: 0)"); return 1
    for f in falhas: print(f)
    print(f"Verificação: {conferidos-len([f for f in falhas if f.startswith('FALHA: número')])}/{conferidos} números conferidos (kpis.json: {x}, relatorio_qualidade.md: {y})")
    return 1 if falhas else 0
if __name__=="__main__": sys.exit(main())
