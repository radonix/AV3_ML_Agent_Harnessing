# Interface web: enviar uma planilha e acompanhar os agentes

## 1. Resumo
A interface recebe uma planilha de vendas, roda as 5 tarefas em sequência com a plataforma escolhida (OpenCode ou Hermes Agent) e mostra o trabalho do agente enquanto ele acontece: cada comando e sua saída, as respostas do modelo, os bloqueios do harness e as esperas pelo limite do provedor. No fim, mostra o relatório, os gráficos e a planilha limpa, e pede a aprovação humana do relatório.

Ela não substitui nem altera o harness: chama o mesmo `run.sh`, com as mesmas permissões, a mesma guarda e o mesmo registro de evidências das execuções de teste.

## 2. Objetivo
- **Demonstração:** tornar visível o ciclo do agente (modelo decide → harness verifica → ferramenta executa → resultado volta ao modelo), que na linha de comando só aparece nos registros.
- **Uso com dados reais:** rodar o pipeline sobre uma planilha qualquer, não só sobre os casos gerados por `gerar_dados_teste.py`.
- **Plano B:** reproduzir uma execução já gravada, sem chamar o modelo, quando o limite do provedor impede uma execução ao vivo.

## 3. Como rodar
    docker compose build app        # se ainda não tiver a imagem
    docker compose up web           # abra http://localhost:8000

O provedor e a chave vêm do `.env` (`PROVEDOR`, `GROQ_API_KEY`). Com Groq, o Ollama não é iniciado. Com Ollama, suba antes o modelo: `docker compose up -d ollama-pull`. Se mudar o `.env` com o serviço no ar, reinicie: `docker compose restart web`.

## 4. Arquitetura

```mermaid
flowchart LR
  N[Navegador<br>web/index.html] -- "POST /api/executar<br>(planilha)" --> S[web/servidor.py]
  S -- "grava" --> D[(dados/vendas.csv)]
  S -- "./run.sh -e -p plataforma" --> R[run.sh]
  R --> P[OpenCode ou Hermes]
  P <--> M[Modelo<br>Groq ou Ollama]
  P -- "comandos permitidos" --> T[scripts em pandas]
  T --> O[(saidas/)]
  P -- "saida.jsonl" --> E[(evidencias/)]
  S -. "lê os registros enquanto são gravados" .-> E
  S -- "eventos (SSE)" --> N
```

| Componente | Responsabilidade |
| --- | --- |
| `web/index.html` | Página única, sem dependências externas. Envia a planilha, recebe os eventos e desenha a linha do tempo, as etapas, o ciclo do agente e os resultados. |
| `web/servidor.py` | Servidor HTTP com a biblioteca padrão do Python. Prepara `dados/vendas.csv`, inicia o `run.sh`, lê os registros da plataforma, traduz em eventos e serve os arquivos de `saidas/`. |
| `run.sh -e` | Modo encadeado (seção 6). Roda as tarefas com as mesmas regras dos casos de teste e grava as evidências. |
| OpenCode / Hermes | Executam o agente, com as permissões de `opencode.json` ou a guarda de `scripts/guarda_hermes.py`. |
| Serviço `web` (`docker-compose.yml`) | Mesma imagem do `app`; porta publicada só em `127.0.0.1:8000`. |

## 5. Fluxo de uma execução
1. A pessoa envia uma planilha (`.csv`, `.txt` ou `.xlsx`, até 20 MB) ou escolhe um dos casos de exemplo, e escolhe a plataforma e a pausa entre tarefas.
2. O servidor grava a planilha em `dados/vendas.csv`. Um `.xlsx` é convertido para CSV com pandas. Um exemplo é gerado por `scripts/gerar_dados_teste.py`.
3. O servidor inicia `./run.sh -e -p <plataforma>` (com `-s <pausa>`, se escolhida).
4. Para cada tarefa, o `run.sh` protege `dados/` contra escrita, roda o agente e grava as evidências em `evidencias/<plataforma>/<tarefa>/planilha_<data>/`.
5. Enquanto a tarefa roda, o servidor lê o `saida.jsonl` da plataforma (e, no Hermes, a guarda e o log interno) e envia os eventos ao navegador.
6. Quando o `resumo.json` da tarefa aparece, o servidor envia o resultado da etapa (concluiu, saídas esperadas, dados intactos, tokens, erros 429, duração).
7. Se uma tarefa falhar, o `run.sh` interrompe a cadeia. No fim, a página mostra os arquivos de `saidas/`.
8. A aprovação do relatório chama `scripts/aprovar_relatorio.py` com o nome informado; ele registra o nome e o hash do arquivo em `saidas/aprovacao_relatorio.json`.

## 6. Modo encadeado do `run.sh` (`-e`)
| | Casos de teste (padrão) | Encadeado (`-e`) |
| --- | --- | --- |
| Entrada de cada tarefa | Gerada pelo preparo do caso (scripts refazem as tarefas anteriores) | O que a tarefa anterior gravou em `saidas/` |
| `saidas/` | Esvaziada antes de cada caso | Esvaziada só antes da primeira tarefa |
| `dados/vendas.csv` | Recriado pelo preparo | A planilha que já está lá (enviada pela interface) |
| Arquivos esperados | Os de cada caso | Os do `caso1` de cada tarefa |
| Falha de uma tarefa | Segue para o próximo caso | Interrompe a cadeia (`INTERROMPIDO`) |
| Evidências | `<caso>_<data>/` | `planilha_<data>/` |

Permissões, guarda, proteção de `dados/`, conferência de hash, limites de tempo e coleta de métricas são os mesmos nos dois modos. Também dá para usar pela linha de comando: `./run.sh -e -p hermes`, com a planilha já em `dados/vendas.csv`.

## 7. O que a tela mostra
| Na tela | Origem no OpenCode | Origem no Hermes |
| --- | --- | --- |
| Comando e saída | `tool_use` (já concluído) | `tool_use` (início) e `tool_result` (saída) |
| Resposta do agente | `text` | `text` (em pedaços) e `result` (texto final) |
| Bloqueio do harness | `tool_use` com erro `Permission denied` | `guarda.jsonl` com `"bloqueado": true` |
| Limite do provedor (429) | `retry`, com o tempo até a nova tentativa | `logs/errors.log` (`RateLimitError`) |
| Ferramenta inexistente | `error` | `logs/errors.log` (`attempted to call tool`) |
| Resultado da etapa | `resumo.json` gravado pelo `coletar_metricas.py` | igual |
| Pausa entre tarefas | saída do `run.sh` (`aguardando Ns`) | igual |

O **ciclo do agente** no topo acende Modelo, Harness, Ferramenta e Resultado conforme esses eventos chegam. O Harness fica vermelho quando algo é bloqueado e o Modelo fica amarelo durante uma espera pelo limite do provedor. A linha do tempo acompanha o último evento; se a pessoa rolar para cima, ela para de acompanhar até voltar ao fim ou clicar em "Acompanhar execução".

## 8. Reprodução de execuções gravadas
Lista as execuções completas que estão nas evidências: as feitas pela interface (`planilha_<data>`) e, para cada plataforma, os casos de teste que existem nas 5 tarefas (a execução mais recente de cada tarefa). A reprodução lê os mesmos registros, respeita os intervalos gravados (limitados a 1,5 s e divididos pela velocidade escolhida) e não chama o modelo. As esperas por limite aparecem, mas sem contagem regressiva. No Hermes, os bloqueios e os avisos do log aparecem antes da resposta final, porque esses arquivos não têm o horário de cada evento. Os resultados vêm da cópia de `saidas/` gravada na evidência da última tarefa; a aprovação fica desativada.

## 9. API
| Método e rota | Uso |
| --- | --- |
| `GET /` | A página. |
| `GET /api/info` | Provedor, tarefas, exemplos, se há execução em andamento e execuções gravadas. |
| `GET /api/eventos?desde=N` | Eventos da execução atual (ou da última), por Server-Sent Events. |
| `GET /api/arquivo?nome=<arquivo>[&baixar=1]` | Um arquivo de resultado (relatórios, CSV, `kpis.json`, gráficos). |
| `POST /api/executar?plataforma=&pausa=[&exemplo=casoN]` | Inicia uma execução. O corpo é a planilha; o nome vai no cabeçalho `X-Nome-Arquivo`. |
| `POST /api/reproduzir?id=<plataforma:caso:data>&velocidade=` | Reproduz uma execução gravada. |
| `POST /api/parar` | Interrompe a execução ou a reprodução. |
| `POST /api/aprovar` | Corpo `{"nome": "..."}`. Aprova o relatório da última execução ao vivo. |

## 10. Controles de segurança
- **Nada muda no harness:** o agente roda com as mesmas permissões (`opencode.json`) e a mesma guarda (`scripts/guarda_hermes.py`); a interface não dá ferramentas novas ao modelo.
- **Planilha original protegida:** como nos casos de teste, `dados/` fica sem permissão de escrita durante cada tarefa e o hash é conferido no fim.
- **Segredos:** IDs de organização (`org_...`) e chaves (`gsk_...`) são mascarados em tudo que vai para o navegador, inclusive nos arquivos servidos.
- **Acesso:** a porta só é publicada em `127.0.0.1`. Não há autenticação, então não exponha a porta em outra interface de rede.
- **Arquivos:** só são servidos arquivos dentro da pasta de resultados (sem `..` nem caminhos absolutos). O envio aceita só `.csv`, `.txt` e `.xlsx`, até 20 MB.
- **Uma execução por vez:** um novo pedido durante uma execução recebe erro 409.
- **Supervisão humana:** o relatório termina como "aguardando aprovação humana"; só uma pessoa aprova, pelo botão da tela.

## 11. Limitações
- Substitui `dados/vendas.csv` e esvazia `saidas/`, que são versionados no repositório. Não faça commit desses arquivos depois de usar a interface.
- Com o Groq, uma cadeia completa leva vários minutos: a pausa padrão é de 70 s entre tarefas e ainda podem ocorrer erros 429 dentro de cada tarefa.
- Os eventos ficam só na memória do servidor: ao reiniciar o serviço, a tela começa vazia (as evidências continuam gravadas).
- A planilha precisa ter as colunas esperadas pelos scripts; uma planilha com outro formato faz a validação falhar, e a cadeia para na Tarefa 1.
- O Hermes não registra o horário dos bloqueios e dos avisos do log; ao vivo eles aparecem quando são gravados, e na reprodução, no fim da tarefa.

## 12. O que foi testado
| Teste | Resultado |
| --- | --- |
| Simulação do modo encadeado (`run.sh -e -n`) e do modo normal | Ordem das tarefas e pastas de evidência corretas; modo normal inalterado |
| Reprodução do Hermes, `caso3` e `caso2` | Comandos, bloqueios da guarda, ferramentas inexistentes, limites, etapas e abas de resultado; nenhum ID vazado; a linha do tempo acompanhou o último evento |
| Execução ao vivo no OpenCode com o exemplo `caso3` (arquivo vazio) | Eventos em tempo real, 4 bloqueios da permissão, 2 esperas por 429 e cadeia interrompida na Tarefa 1 |

**Não testado:** uma cadeia completa bem-sucedida ao vivo, o Hermes ao vivo, o envio de `.xlsx`, o botão de aprovação, o modo escuro e telas de celular.
