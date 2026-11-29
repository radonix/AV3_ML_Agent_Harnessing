# Relatório executivo de vendas — 2026-01-01 a 2026-06-30

Situação: AGUARDANDO APROVAÇÃO HUMANA

## Resumo executivo

A receita total líquida foi R$ 38.162.160,00.
Foram registradas 498 vendas, com ticket médio de R$ 76.631,33.
O melhor mês foi 2026-05, com receita de R$ 35.562.150,00.
A região líder foi SP (93,04% de participação) e o produto líder foi Notebook (96,20%).

## Principais indicadores

| Indicador | Valor | Origem |
| --- | --- | --- |
| Receita líquida | R$ 38.162.160,00 | `receita_total` |
| Receita bruta | R$ 38.162.400,00 | `receita_bruta` |
| Vendas | 498 | `quantidade_vendas` |
| Devoluções | 1 | `devolucoes` |
| Valor das devoluções | R$ 240,00 | `valor_devolucoes` |
| Ticket médio | R$ 76.631,33 | `ticket_medio` |

## Análise por período, região, produto e vendedor

### Receita por mês

| Mês | Receita | Vendas | Crescimento |
| --- | --- | --- | --- |
| 2026-01 | R$ 604.110,00 | 97 | — |
| 2026-02 | R$ 456.740,00 | 58 | -24,39% |
| 2026-03 | R$ 664.860,00 | 94 | 45,57% |
| 2026-04 | R$ 441.980,00 | 85 | -33,52% |
| 2026-05 | R$ 35.562.150,00 | 93 | 7946,10% |
| 2026-06 | R$ 432.320,00 | 71 | -98,78% |

### Receita por região

| Região | Receita | Vendas | Participação |
| --- | --- | --- | --- |
| SP | R$ 35.505.060,00 | 84 | 93,04% |
| RS | R$ 814.060,00 | 107 | 2,13% |
| PR | R$ 745.750,00 | 110 | 1,95% |
| RJ | R$ 580.300,00 | 96 | 1,52% |
| MG | R$ 516.990,00 | 101 | 1,35% |

### Receita por produto

| Produto | Receita | Vendas | Participação |
| --- | --- | --- | --- |
| Notebook | R$ 36.711.500,00 | 83 | 96,20% |
| Mesa | R$ 644.400,00 | 89 | 1,69% |
| Monitor | R$ 367.200,00 | 73 | 0,96% |
| Cadeira | R$ 326.200,00 | 78 | 0,85% |
| Teclado | R$ 70.200,00 | 82 | 0,18% |
| Mouse | R$ 37.520,00 | 91 | 0,10% |
| Não informado | R$ 5.140,00 | 2 | 0,01% |

### Receita por vendedor

| Vendedor | Receita | Vendas | Participação |
| --- | --- | --- | --- |
| Diego | R$ 35.532.280,00 | 90 | 93,11% |
| Carla | R$ 736.910,00 | 121 | 1,93% |
| Elisa | R$ 720.920,00 | 97 | 1,89% |
| Ana | R$ 599.270,00 | 100 | 1,57% |
| Bruno | R$ 572.780,00 | 90 | 1,50% |

![Receita por mes](graficos/receita_por_mes.png)
![Receita por regiao](graficos/receita_por_regiao.png)
![Top5 produtos](graficos/top5_produtos.png)
![Receita por vendedor](graficos/receita_por_vendedor.png)

## Destaques e pontos de atenção

- Maior queda mensal: 2026-06 (-98,78%). Base: `receita_por_mes`.
- Concentração: Notebook representa 96,20% da receita. Base: `receita_por_produto`.
- Foram registradas 1 devoluções, no valor de R$ 240,00. Base: `devolucoes`, `valor_devolucoes`.
- A qualidade identificou problemas registrados no relatório. Base: `relatorio_qualidade.md`.

## Recomendações

- Acompanhar a evolução mensal da receita.
  Base: `receita_por_mes`.
- Acompanhar a distribuição de receita entre as regiões.
  Base: `receita_por_regiao`.
- Acompanhar a concentração de receita entre os produtos.
  Base: `receita_por_produto`.

## Nota sobre a qualidade dos dados

Linhas analisadas: 500.
Tipos de problema: 7; ocorrências registradas: 16.

Problemas identificados:
- valor nulo/vazio: 2 ocorrência(s) (produto).
- valor nulo/vazio: 2 ocorrência(s) (quantidade).
- valor negativo: 1 ocorrência(s) (quantidade).
- valor negativo: 1 ocorrência(s) (preco_unitario).
- valor negativo: 2 ocorrência(s) (valor_total).
- valor_total diferente de quantidade × preco_unitario: 2 ocorrência(s) (valor_total).
- categoria escrita de formas diferentes: 6 ocorrência(s) (regiao).

Avisos: 1.
- valor atípico (fora de 3×IQR): 1 ocorrência(s) (quantidade).
Os indicadores podem estar distorcidos por problemas graves ou valores atípicos mantidos.
