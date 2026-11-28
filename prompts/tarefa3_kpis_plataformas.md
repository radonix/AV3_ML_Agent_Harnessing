Tarefa 3: calcule os indicadores de vendas.
Regras fixas, já implementadas no script: receita líquida é quantidade × preço, devoluções diminuem a receita, receita bruta soma só quantidade positiva, ticket médio é receita bruta ÷ vendas, os meses são contínuos, agrupamentos usam desempate alfabético e todos os valores finais são arredondados com duas casas.
1) Rode `python3 scripts/calcular_kpis.py saidas/vendas_limpas.csv -o saidas/kpis.json`. Se terminar com ERRO, informe o erro e pare.
2) Rode `python3 scripts/verificar_kpis.py saidas/vendas_limpas.csv saidas/kpis.json`.
3) Responda copiando literalmente, sem reescrever: as linhas que começam com `KPIs:`, `Top 5 produtos:`, `Top 5 vendedores:` da saída do passo 1 e a linha `Verificação:` do passo 2. Não escreva outros números.
