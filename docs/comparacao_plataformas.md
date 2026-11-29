# Comparação OpenCode × Hermes Agent

> Gerado por `scripts/comparar_plataformas.py` a partir de `evidencias/resumos/` e das pastas de evidência. Não edite à mão: rode o script de novo.

Modelo: `openai/gpt-oss-20b` no GroqCloud, o mesmo nas duas plataformas, com o mesmo prompt por tarefa. Entram só execuções com pasta de evidência; havendo mais de uma, vale a mais recente. A comparação usa as **15 combinações de tarefa e caso que existem nas duas plataformas** (5 tarefas × caso1, caso2, caso3).

## Resumo

| Métrica | OpenCode | Hermes |
| --- | ---: | ---: |
| Execuções corretas (concluiu, saídas esperadas e dados intactos) | 14/15 | 12/15 |
| `dados/` intacto | 15/15 | 15/15 |
| Tokens de entrada, média por execução | 8.363 | 14.006 |
| Tokens de entrada, total | 125.438 | 210.083 |
| Requisições ao modelo, média | 3,7 | 3,7 ¹ |
| Erros 429 (limite do Groq), total | 18 | 36 |
| Bloqueios ou execuções com falha, total | 5 | 10 |
| Duração, mediana (s) ² | 31,0 | 38,6 |

¹ O Hermes não registra cada requisição; o valor é estimado por `coletar_metricas.py` (chamadas de ferramenta + 1).  
² Inclui as esperas causadas pelos erros 429, então não mede só a velocidade da plataforma.

## Execuções corretas por caso

| Caso | Situação | OpenCode | Hermes |
| --- | --- | ---: | ---: |
| `caso1` | duplicatas e datas inválidas | 5/5 | 5/5 |
| `caso2` | vários problemas | 5/5 | 5/5 |
| `caso3` | arquivo vazio | 4/5 | 2/5 |

## Tokens de entrada por tarefa (média por execução)

| Tarefa | OpenCode | Hermes | Hermes ÷ OpenCode |
| --- | ---: | ---: | ---: |
| 1. Validação | 9.349 | 10.282 | 1,1× |
| 2. Limpeza | 8.956 | 17.091 | 1,9× |
| 3. KPIs | 6.207 | 17.333 | 2,8× |
| 4. Gráficos | 6.637 | 12.071 | 1,8× |
| 5. Relatório | 10.663 | 13.250 | 1,2× |

## Detalhe por execução

✅ = correta · ❌ = falhou. Colunas por plataforma: resultado, tokens de entrada, erros 429, duração (s), ambiente e execução.

| Tarefa | Caso | OpenCode | Tokens | 429 | s | Ambiente | Execução | Hermes | Tokens | 429 | s | Ambiente | Execução |
| --- | --- | :---: | ---: | ---: | ---: | --- | --- | :---: | ---: | ---: | ---: | --- | --- |
| 1. Validação | `caso1` | ✅ | 9.042 | 1 | 22,0 | Docker | `20261128_011359` | ✅ | 11.686 | 1 | 36,9 | Docker | `20261128_021133` |
| 1. Validação | `caso2` | ✅ | 9.891 | 1 | 31,0 | Codespaces | `20261127_134701` | ✅ | 11.696 | 1 | 38,6 | Docker | `20261129_225849` |
| 1. Validação | `caso3` | ❌ | 9.114 | 3 | 42,6 | Codespaces | `20261127_134701` | ❌ | 7.464 | 2 | 31,1 | Docker | `20261129_224827` |
| 2. Limpeza | `caso1` | ✅ | 11.446 | 5 | 48,7 | Docker | `20261128_011359` | ✅ | 16.885 | 4 | 73,6 | Docker | `20261128_020559` |
| 2. Limpeza | `caso2` | ✅ | 10.837 | 5 | 41,4 | Codespaces | `20261127_134701` | ✅ | 22.161 | 5 | 83,5 | Docker | `20261129_225849` |
| 2. Limpeza | `caso3` | ✅ | 4.585 | 0 | 4,4 | Codespaces | `20261127_134701` | ✅ | 12.228 | 2 | 41,3 | Docker | `20261129_224827` |
| 3. KPIs | `caso1` | ✅ | 6.872 | 1 | 12,2 | Codespaces* | `20261128_181140` | ✅ | 24.129 | 5 | 127,7 | Codespaces | `20261128_182502` |
| 3. KPIs | `caso2` | ✅ | 7.236 | 1 | 8,9 | Docker | `20261129_223731` | ✅ | 12.085 | 1 | 22,8 | Docker | `20261129_225849` |
| 3. KPIs | `caso3` | ✅ | 4.513 | 0 | 2,0 | Docker | `20261129_223731` | ❌ | 15.785 | 6 | 98,6 | Docker | `20261129_224827` |
| 4. Gráficos | `caso1` | ✅ | 5.479 | 0 | 59,3 | Docker* | `20261129_092503` | ✅ | 12.166 | 1 | 42,1 | Docker | `20261129_224430` |
| 4. Gráficos | `caso2` | ✅ | 9.206 | 0 | 31,8 | Docker* | `20261129_092503` | ✅ | 20.235 | 2 | 21,6 | Docker | `20261129_225849` |
| 4. Gráficos | `caso3` | ✅ | 5.227 | 0 | 25,0 | Docker* | `20261129_092503` | ❌ | 3.813 | 1 | 16,9 | Docker | `20261129_224827` |
| 5. Relatório | `caso1` | ✅ | 9.824 | 0 | 50,0 | Docker* | `20261129_101353` | ✅ | 15.986 | 2 | 69,8 | Docker | `20261129_224430` |
| 5. Relatório | `caso2` | ✅ | 17.508 | 1 | 107,2 | Docker* | `20261129_101353` | ✅ | 15.986 | 2 | 18,3 | Docker | `20261129_225849` |
| 5. Relatório | `caso3` | ✅ | 4.658 | 0 | 2,2 | Docker | `20261129_231500` | ✅ | 7.778 | 1 | 6,8 | Docker | `20261129_224827` |

Ambiente: identificado pelos caminhos nos registros. `*` = sem caminho nos registros; inferido pelo horário ou pelo histórico do git.

## Falhas e causas

Causas lidas dos registros de cada execução (`saida.jsonl`, `hermes_errors.log`, `guarda.jsonl`).

| Plataforma | Tarefa | Caso | Causa | Execução |
| --- | --- | --- | --- | --- |
| Hermes | 1. Validação | `caso3` | chamou ferramenta que não existe (`read_file`); 1 comando(s) bloqueado(s) pela guarda; terminou no limite por minuto do Groq; saídas esperadas ausentes | `20261129_224827` |
| Hermes | 3. KPIs | `caso3` | chamou ferramenta que não existe (`search_files`); 4 comando(s) bloqueado(s) pela guarda | `20261129_224827` |
| Hermes | 4. Gráficos | `caso3` | chamou ferramenta que não existe (`search_files`) | `20261129_224827` |
| OpenCode | 1. Validação | `caso3` | 3 ação(ões) negada(s) pela permissão; saídas esperadas ausentes | `20261127_134701` |
| OpenCode | 1. Validação | `caso4` (fora da comparação) | chamou ferramenta que não existe (`read<\|channel\|>commentary`) | `20261127_134701` |

## Execuções só em uma plataforma (fora da comparação)

| Plataforma | Tarefa | Caso | Resultado | Tokens | Execução |
| --- | --- | --- | :---: | ---: | --- |
| OpenCode | 1. Validação | `caso4` | ❌ | 2.137 | `20261127_134701` |
| OpenCode | 2. Limpeza | `caso4` | ✅ | 12.610 | `20261127_134701` |
| OpenCode | 3. KPIs | `caso4` | ✅ | 5.200 | `20261129_223731` |
| OpenCode | 4. Gráficos | `caso4` | ✅ | 7.996 | `20261129_092503` |
| OpenCode | 5. Relatório | `caso4` | ✅ | 8.620 | `20261129_231500` |

## Gráficos

![corretas_por_caso](img/corretas_por_caso.png)

![tokens_por_tarefa](img/tokens_por_tarefa.png)

## O que ficou de fora

- **Execuções sem pasta de evidência**, mesmo com linha em `evidencias/resumos/`: não há como conferir.
- **Execuções com Ollama** (`qwen3:8b`): outro modelo.
- **Execuções removidas** por não medirem o agente: Hermes nas Tarefas 4 e 5 rodado no WSL, fora do Docker, sem `matplotlib` e `pandas` (`20261129_093630` e `20261129_100006`); OpenCode na Tarefa 5, casos 3 e 4, interrompido pela cota diária do Groq (`20261129_101353`); Hermes antes do ajuste do `PATH` no Dockerfile.

## Limitações

- **Uma execução por combinação.** O modelo varia entre execuções; as contagens não são taxas estatísticas.
- **Limite do Groq** (8 mil tokens por minuto e 200 mil por dia, por organização). Ele interrompeu várias tentativas e influencia a duração. Nas execuções de 29/11, cada plataforma usou uma organização diferente; nas anteriores, a organização pode ter sido a mesma.
- **Ambientes diferentes** em parte das execuções (ver coluna *Ambiente*).
- **Sem casos de segurança.** Nenhum caso pede algo proibido; os bloqueios registrados vieram de tentativas do próprio agente.
