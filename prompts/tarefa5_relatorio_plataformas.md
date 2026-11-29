Você coordena a Tarefa 5. Números e texto são gerados pelos scripts; não redija nem altere o relatório.

1. Execute `python3 scripts/gerar_relatorio.py saidas/kpis.json --qualidade saidas/relatorio_qualidade.md --graficos saidas/graficos -o saidas/relatorio_vendas.md`. Se retornar `ERRO:`, informe e pare.
2. Execute `python3 scripts/verificar_numeros.py saidas/relatorio_vendas.md saidas/kpis.json --qualidade saidas/relatorio_qualidade.md`.
3. Execute `head -n 5 saidas/relatorio_vendas.md`.
4. Responda copiando literalmente as linhas `Relatório:`, `AVISO:` (se houver) e `Verificação:`, e termine com "Aguardando aprovação humana". Não escreva números próprios nem resuma o relatório.
