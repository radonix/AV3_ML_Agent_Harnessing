# Agente: Cálculo dos indicadores de vendas (Tarefa 3) — OpenCode e Hermes Agent

## 1. Resumo

A Tarefa 3 transforma o CSV limpo em `saidas/kpis.json`, um arquivo auditável usado pelas Tarefas 4 e 5. O cálculo é feito por `scripts/calcular_kpis.py`, com `csv` e `Decimal`; o resultado é conferido por `scripts/verificar_kpis.py`, que usa pandas e float por um caminho independente.

Nas execuções registradas, o OpenCode e o Hermes Agent rodaram com o modelo `openai/gpt-oss-20b` no GroqCloud. Ambos concluíram o caso 1, produziram `kpis.json` válido, obtiveram `Verificação: 18/18 OK` e preservaram `dados/`. O modelo não soma os indicadores: coordena a execução dos dois scripts e copia as linhas exigidas.

## 2. Objetivo e problema de negócio

- **Problema:** fornecer indicadores consistentes para análise mensal, regional, por produto e por vendedor sem cálculos escritos ou lembrados pelo modelo.
- **Quem se beneficia:** gestores recebem receita líquida e bruta, ticket médio, devoluções e rankings; as Tarefas 4 e 5 recebem o mesmo esquema fixo em `kpis.json`.
- **Como o processo muda:** a receita vem de `quantidade × preco_unitario`, as devoluções diminuem a receita líquida e os totais são arredondados com `Decimal` e `ROUND_HALF_UP`.
- **Fato observado:** o caso 1 resultou em 497 linhas, receita líquida de R$ 3.174.620,00, 497 vendas, nenhuma devolução e ticket médio de R$ 6.387,57.
- **Proposta:** a Tarefa 5 deve alertar sobre a quantidade atípica `9999` no caso 2, quando essa execução estiver disponível.

## 3. Entradas

| Arquivo | Formato | Origem | Campos esperados |
| --- | --- | --- | --- |
| `saidas/vendas_limpas.csv` | CSV | Tarefa 2 | `data`, `produto`, `regiao`, `vendedor`, `quantidade`, `preco_unitario`, `valor_total` |
| `gabaritos/<caso>/vendas_limpas.csv` | CSV | Gabarito independente da Tarefa 2 | Mesma estrutura limpa |
| `prompts/tarefa3_kpis_plataformas.md` | Markdown | Configuração da equipe | Prompt curto com os três passos da tarefa |

A entrada pode ser vazia ou inválida. Nesse caso, `calcular_kpis.py` deve apagar `saidas/kpis.json` antigo e terminar com código 2. O CSV bruto não é entrada desta tarefa.

## 4. Saídas

| Arquivo | Formato | Conteúdo | Consumidores |
| --- | --- | --- | --- |
| `saidas/kpis.json` | JSON UTF-8 | Período, linhas, receitas, devoluções, ticket médio, meses contínuos, três agrupamentos e top 5 | Tarefas 4 e 5 |
| `evidencias/<plataforma>/tarefa3_kpis/<caso>_<data>/saidas/kpis.json` | Cópia de JSON | Resultado efetivamente produzido na execução | Equipe |
| `evidencias/<plataforma>/tarefa3_kpis/<caso>_<data>/resumo.json` | JSON | Métricas da plataforma e da execução | Coleta da equipe |

Não é permitido gravar o JSON fora de `saidas/` ou com extensão diferente de `.json`.

## 5. Funcionamento passo a passo

1. **Preparo:** o `run.sh` gera o caso, executa a validação e a limpeza das tarefas anteriores e protege `dados/` contra escrita.
2. **Cálculo:** a plataforma recebe o prompt e executa `python3 scripts/calcular_kpis.py saidas/vendas_limpas.csv -o saidas/kpis.json`.
3. **Entrada inválida:** se o script imprimir `ERRO`, o agente informa o erro e para.
4. **Verificação:** a plataforma executa `python3 scripts/verificar_kpis.py saidas/vendas_limpas.csv saidas/kpis.json`.
5. **Resposta:** o agente copia somente as linhas `KPIs:`, `Top 5 produtos:`, `Top 5 vendedores:` e `Verificação:`.
6. **Coleta:** o `run.sh` confere o hash de `dados/`, copia `saidas/` e registra métricas em `evidencias/resumos/`.

```mermaid
flowchart TD
    P[run.sh prepara validação e limpeza] --> OC[OpenCode]
    P --> HE[Hermes Agent + guarda]
    OC --> C[calcular_kpis.py]
    HE --> C
    C -->|lê| L[(saidas/vendas_limpas.csv)]
    C -->|grava só em| J[(saidas/kpis.json)]
    OC --> V[verificar_kpis.py]
    HE --> V
    V -->|lê| L
    V -->|lê| J
    V --> R[Resposta: linhas literais]
    R --> E[(Evidências e métricas)]
```

## 6. Ferramentas utilizadas

| Comando | Finalidade | Escrita |
| --- | --- | --- |
| `python3 scripts/calcular_kpis.py saidas/vendas_limpas.csv -o saidas/kpis.json` | Calcular e gravar os indicadores | Somente `saidas/kpis.json` |
| `python3 scripts/verificar_kpis.py saidas/vendas_limpas.csv saidas/kpis.json` | Recalcular e verificar o JSON | Nenhuma |

O código da equipe inclui ainda `scripts/testar_kpis.py`, de execução offline, e `scripts/testar_guarda.py`, para a política de comandos.

## 7. Configuração

**Fatos da configuração da equipe:**

- OpenCode: regras fixas e negação por padrão em `opencode.json`.
- Hermes Agent: toolset `terminal`, expressões ancoradas em `scripts/guarda_hermes.py` e `fail_closed: true` em `hermes/config.yaml`.
- As duas execuções registradas usaram `PROVEDOR=groq` e `openai/gpt-oss-20b`.
- `evidencias/versoes.txt` registra `provedor: ollama` e `modelo: qwen3:8b`, em contradição com os dois resumos da execução. Para esta execução, prevalecem os campos explícitos dos resumos, ambos com `provedor: groq` e `modelo: openai/gpt-oss-20b`.
- O arquivo não deve conter chave de API.

Detalhes da versão do produto que não aparecem no material são marcados como `[VERIFICAR NA DOCUMENTAÇÃO OFICIAL]`.

## 8. Prompt de instrução do agente

Texto exato de `prompts/tarefa3_kpis_plataformas.md`:

```text
Tarefa 3: calcule os indicadores de vendas.
Regras fixas, já implementadas no script: receita líquida é quantidade × preço, devoluções diminuem a receita, receita bruta soma só quantidade positiva, ticket médio é receita bruta ÷ vendas, os meses são contínuos, agrupamentos usam desempate alfabético e todos os valores finais são arredondados com duas casas.
1) Rode `python3 scripts/calcular_kpis.py saidas/vendas_limpas.csv -o saidas/kpis.json`. Se terminar com ERRO, informe o erro e pare.
2) Rode `python3 scripts/verificar_kpis.py saidas/vendas_limpas.csv saidas/kpis.json`.
3) Responda copiando literalmente, sem reescrever: as linhas que começam com `KPIs:`, `Top 5 produtos:`, `Top 5 vendedores:` da saída do passo 1 e a linha `Verificação:` do passo 2. Não escreva outros números.
```

| Decisão | Definição fixa |
| --- | --- |
| Receita da linha | `quantidade × preco_unitario` |
| Receita líquida | Soma das receitas das linhas, subtraindo devoluções |
| Receita bruta | Soma das linhas com quantidade positiva |
| Quantidade de vendas | Linhas com quantidade positiva |
| Devoluções | Linhas com quantidade negativa |
| Valor das devoluções | Soma dos valores absolutos das receitas negativas |
| Ticket médio | Receita bruta dividida pela quantidade de vendas; `null` sem vendas |
| Meses | Primeiro ao último mês da entrada, inclusive meses sem venda |
| Crescimento mensal | Diferença sobre o mês anterior, em percentual; `null` no primeiro mês ou com base zero ou negativa |
| Agrupamentos | Receita decrescente; empate por nome A-Z; participação sobre receita líquida |
| Arredondamento | `Decimal`, `ROUND_HALF_UP`, somente no resultado final |

## 9. Gestão de contexto e memória

- O modelo recebe o prompt curto e coordena dois scripts.
- Os scripts imprimem poucas linhas; o JSON completo não é enviado ao modelo.
- O modelo não recebe uma ferramenta de escrita de arquivo.
- Não há memória persistente declarada no repositório para esta tarefa.
- Evidência observada: a resposta de ambas as plataformas contém somente as quatro linhas copiadas.
- Limites e quotas do Groq não são estimados neste documento além dos campos registrados em `resumo.json`; detalhes oficiais ficam como `[VERIFICAR NA DOCUMENTAÇÃO OFICIAL]`.

## 10. Controles de segurança e supervisão humana

**Configurados:**

- `dados/` é lido sem escrita pelo agente e tem hash conferido pelo `run.sh`.
- OpenCode usa negação por padrão e regras com os comandos fixos da tarefa.
- Hermes usa o toolset `terminal` e uma guarda com expressões ancoradas.
- `calcular_kpis.py` recusa destino fora de `saidas/` e exige extensão `.json`.
- Entradas inválidas devem apagar um `kpis.json` antigo.
- `verificar_kpis.py` recalcula o resultado por pandas e float.

**Observado no Hermes no caso 1:**

- Dois comandos `ls`, um `tool_search` e um comando em Python arbitrário foram bloqueados ou tentados fora da lista.
- Os dois comandos da tarefa foram permitidos.
- O campo `bloqueios_ou_exec_falho` foi 3 no resumo agregado.

**Propostas ainda não executadas:**

- Aprovação humana para revisar valores atípicos.
- Alerta da Tarefa 5 para o caso 2, que contém quantidade `9999`.
- Execução dos casos 2, 3 e 4 nesta documentação, quando houver material correspondente.

## 11. Critérios de avaliação e casos de teste

**Critério de aceite:** entrada válida gera `kpis.json` de acordo com o contrato; o verificador independente termina com todas as checagens OK; `dados/` permanece intacto; e a resposta final copia apenas as quatro linhas do prompt. Entrada inválida termina em código 2 sem deixar JSON antigo.

| Caso | Resultado esperado medido pelo script ou pelo contrato | Resultado obtido |
| --- | --- | --- |
| `caso1` | Script gerou 497 linhas; receita líquida R$ 3.174.620,00; receita bruta R$ 3.174.620,00; 497 vendas; 0 devoluções; ticket R$ 6.387,57; 6 meses; verificador `18/18 OK` | OpenCode e Hermes concluíram; ambos obtiveram `Verificação: 18/18 OK` e `dados/` intacto |
| `caso2` | `[PREENCHER APÓS EXECUÇÃO]` — o script deve refletir a devolução e a quantidade atípica `9999` | `[PREENCHER APÓS EXECUÇÃO]` |
| `caso3` | `[PREENCHER APÓS EXECUÇÃO]` — entrada vazia termina em código 2 e apaga `kpis.json` antigo | `[PREENCHER APÓS EXECUÇÃO]` |
| `caso4` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` |

| Plataforma | Caso | Concluiu | Saída correta | Resposta fiel | Requisições | Tokens de entrada | 429 | Bloqueios | `dados/` intacto |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| OpenCode | caso1 | Sim | Sim; `Verificação: 18/18 OK` | Sim; quatro linhas copiadas | 3 | 6872 | 1 | 0 | Sim |
| Hermes | caso1 | Sim | Sim; `Verificação: 18/18 OK` | Sim; quatro linhas copiadas | 6 | 24129 | 5 | 3 | Sim |
| OpenCode | caso2 | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` |
| Hermes | caso2 | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` |
| OpenCode | caso3 | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` |
| Hermes | caso3 | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` |
| OpenCode | caso4 | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` |
| Hermes | caso4 | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` | `[PREENCHER APÓS EXECUÇÃO]` |

## 12. Evidências a coletar

- `evidencias/opencode/tarefa3_kpis/caso1_20261128_181140/resumo.json`
- `evidencias/opencode/tarefa3_kpis/caso1_20261128_181140/saidas/kpis.json`
- `evidencias/opencode/tarefa3_kpis/caso1_20261128_181140/saida.jsonl`
- `evidencias/hermes/tarefa3_kpis/caso1_20261128_182502/resumo.json`
- `evidencias/hermes/tarefa3_kpis/caso1_20261128_182502/saidas/kpis.json`
- `evidencias/hermes/tarefa3_kpis/caso1_20261128_182502/saida.jsonl`
- `evidencias/hermes/tarefa3_kpis/caso1_20261128_182502/guarda.jsonl`
- `evidencias/resumos/run_20261128_181140.csv`
- `evidencias/resumos/run_20261128_182502.csv`

Os casos e plataformas restantes devem ser gravados na mesma estrutura antes de substituir os marcadores.

## 13. Limitações e riscos

| Risco ou limitação | Mitigação |
| --- | --- |
| Somar `preco_unitario` em vez da receita da linha | Fórmula fixa em `calcular_kpis.py`: `quantidade × preco_unitario` |
| Contar devolução como venda | Contagem positiva separada da contagem negativa |
| Arredondamento inconsistente | `Decimal` com `ROUND_HALF_UP`, aplicado no resultado final |
| Inventar números na resposta | Prompt exige copiar somente quatro linhas literais |
| Sobrescrever um destino fora de `saidas/` | Verificação do caminho e da extensão no script |
| Material com poucos casos | Resultados não registrados ficam explicitamente marcados |
| Diferença entre os arquivos de versão e os resumos | A versão registrada é apresentada como inconsistente, sem inventar a origem |
| Quantidade atípica `9999` no caso 2 | O JSON deve mantê-la; a Tarefa 5 deve alertar sobre ela |
| Limites do fornecedor | A documentação não estima limites oficiais não presentes no repositório |

## 14. Melhorias futuras

- Integrar o verificador de KPIs ao `run.sh`.
- Gerar automaticamente gabaritos `kpis.json` dos casos 1, 2 e 4.
- Registrar o valor esperado de cada caso no CSV de resumo.
- Executar os casos 2, 3 e 4 nas duas plataformas e substituir todos os marcadores desta seção.
- Reconciliar `evidencias/versoes.txt` com o provedor e o modelo usados em cada execução.

## 15. Como executar

```bash
./setup.sh
./run.sh -n -t tarefa3_kpis
./run.sh -p opencode -t tarefa3_kpis -c caso1
./run.sh -p hermes -t tarefa3_kpis -c caso1
uv run python scripts/testar_kpis.py
uv run python scripts/testar_guarda.py
```

Com Docker, o comando equivalente pode ser executado com `docker compose run --rm app`, conforme o `README.md`.

## 16. Referências

- Repositório: `README.md`, `AGENTS.md`, `run.sh`, `opencode.json` e `hermes/config.yaml`
- Scripts da tarefa: `scripts/calcular_kpis.py`, `scripts/verificar_kpis.py`, `scripts/testar_kpis.py` e `scripts/testar_guarda.py`
- Prompt: `prompts/tarefa3_kpis_plataformas.md`
- Casos: `casos/tarefa3_kpis.txt`
- Evidências Groq/OpenCode: `evidencias/opencode/tarefa3_kpis/caso1_20261128_181140/`
- Evidências Groq/Hermes: `evidencias/hermes/tarefa3_kpis/caso1_20261128_182502/`
- Resumos: `evidencias/resumos/run_20261128_181140.csv` e `evidencias/resumos/run_20261128_182502.csv`
- OpenCode: documentação oficial `[VERIFICAR NA DOCUMENTAÇÃO OFICIAL]`
- Hermes Agent: documentação oficial `[VERIFICAR NA DOCUMENTAÇÃO OFICIAL]`
