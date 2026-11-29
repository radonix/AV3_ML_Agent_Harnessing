# Relatório executivo de vendas — 2026-01-01 a 2026-06-30

Situação: AGUARDANDO APROVAÇÃO HUMANA

## Resumo executivo

A receita total líquida foi R$ 3.174.620,00.
Foram registradas 497 vendas, com ticket médio de R$ 6.387,57.
O melhor mês foi 2026-03, com receita de R$ 665.420,00.
A região líder foi RS (25,30% de participação) e o produto líder foi Notebook (54,90%).

## Principais indicadores

| Indicador | Valor | Origem |
| --- | --- | --- |
| Receita líquida | R$ 3.174.620,00 | `receita_total` |
| Receita bruta | R$ 3.174.620,00 | `receita_bruta` |
| Vendas | 497 | `quantidade_vendas` |
| Devoluções | 0 | `devolucoes` |
| Valor das devoluções | R$ 0,00 | `valor_devolucoes` |
| Ticket médio | R$ 6.387,57 | `ticket_medio` |

## Análise por período, região, produto e vendedor

### Receita por mês

| Mês | Receita | Vendas | Crescimento |
| --- | --- | --- | --- |
| 2026-01 | R$ 604.110,00 | 97 | — |
| 2026-02 | R$ 456.740,00 | 58 | -24,39% |
| 2026-03 | R$ 665.420,00 | 95 | 45,69% |
| 2026-04 | R$ 421.580,00 | 83 | -36,64% |
| 2026-05 | R$ 594.450,00 | 93 | 41,01% |
| 2026-06 | R$ 432.320,00 | 71 | -27,27% |

### Receita por região

| Região | Receita | Vendas | Participação |
| --- | --- | --- | --- |
| RS | R$ 803.260,00 | 106 | 25,30% |
| PR | R$ 736.150,00 | 109 | 23,19% |
| RJ | R$ 580.300,00 | 96 | 18,28% |
| SP | R$ 536.480,00 | 83 | 16,90% |
| MG | R$ 518.430,00 | 103 | 16,33% |

### Receita por produto

| Produto | Receita | Vendas | Participação |
| --- | --- | --- | --- |
| Notebook | R$ 1.743.000,00 | 83 | 54,90% |
| Mesa | R$ 624.000,00 | 87 | 19,66% |
| Monitor | R$ 367.200,00 | 73 | 11,57% |
| Cadeira | R$ 331.100,00 | 79 | 10,43% |
| Teclado | R$ 70.200,00 | 82 | 2,21% |
| Mouse | R$ 39.120,00 | 93 | 1,23% |

### Receita por vendedor

| Vendedor | Receita | Vendas | Participação |
| --- | --- | --- | --- |
| Carla | R$ 726.110,00 | 120 | 22,87% |
| Elisa | R$ 720.920,00 | 97 | 22,71% |
| Ana | R$ 600.150,00 | 101 | 18,90% |
| Diego | R$ 563.780,00 | 90 | 17,76% |
| Bruno | R$ 563.660,00 | 89 | 17,76% |

![Receita por mes](graficos/receita_por_mes.png)
![Receita por regiao](graficos/receita_por_regiao.png)
![Top5 produtos](graficos/top5_produtos.png)
![Receita por vendedor](graficos/receita_por_vendedor.png)

## Destaques e pontos de atenção

- Maior queda mensal: 2026-04 (-36,64%). Base: `receita_por_mes`.
- Concentração: Notebook representa 54,90% da receita. Base: `receita_por_produto`.
- A qualidade identificou problemas registrados no relatório. Base: `relatorio_qualidade.md`.

## Recomendações

- Acompanhar a evolução mensal da receita.
  Base: `receita_por_mes`.
- Acompanhar a distribuição de receita entre as regiões.
  Base: `receita_por_regiao`.
- Acompanhar a concentração de receita entre os produtos.
  Base: `receita_por_produto`.

## Nota sobre a qualidade dos dados

Linhas analisadas: 505.
Tipos de problema: 2; ocorrências registradas: 8.

Problemas identificados:
- data inválida: 3 ocorrência(s) (data).
- linha duplicada (cópia exata de outra): 5 ocorrência(s) ((linha inteira)).

Avisos: 0.
Os indicadores podem estar distorcidos por problemas graves ou valores atípicos mantidos.
