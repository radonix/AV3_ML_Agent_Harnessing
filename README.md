# AV3 — Agent Harness Engineering

Agentes em sequência para gerar relatórios de vendas (a saída de um é a entrada do próximo), executados e comparados em duas plataformas, **OpenCode** e **Hermes Agent**, com o modelo `openai/gpt-oss-20b` no **GroqCloud** (padrão). O `qwen3:8b` rodando localmente no **Ollama** continua disponível como opção. Em todas as tarefas, o modelo só coordena: contagens e correções vêm de scripts em pandas.

Há duas formas de rodar: pela linha de comando (`run.sh`, com os casos de teste) ou pela **interface web** (`web/`), em que se envia uma planilha e se acompanha o agente trabalhando.

## Objetivo
**Problema de negócio:** transformar uma planilha de vendas bruta, muitas vezes com duplicatas, datas inválidas, valores atípicos ou mesmo vazia, em um relatório executivo confiável, com indicadores e gráficos, sem que nenhum número seja inventado ou calculado "de cabeça" pelo modelo de linguagem.

**O que o projeto demonstra:**
- **Agent harnessing:** o agente opera dentro de um ambiente controlado, com prompt curto por tarefa, comandos permitidos explicitamente, pastas de leitura e escrita delimitadas, verificação independente de cada saída e aprovação humana no fim.
- **Comparação entre plataformas:** as mesmas 5 tarefas, com o mesmo modelo e o mesmo prompt, rodam no OpenCode e no Hermes Agent. Medimos acertos, tokens, erros 429, bloqueios e duração (`docs/comparacao_plataformas.md`).
- **Confiabilidade verificável:** cada tarefa tem casos de teste com gabarito, um verificador que recalcula o resultado por outro caminho e evidências gravadas de cada execução.

**Por que essa arquitetura:** LLMs erram contas e "completam" dados que não viram. Por isso o modelo só **coordena**: escolhe e executa scripts determinísticos (pandas e `Decimal`) e copia literalmente as linhas de resultado. Assim o resultado é reprodutível e auditável, e o modelo pode ser trocado (Groq, o padrão, ou Ollama local) sem mudar os números.

## Arquitetura

```mermaid
flowchart LR
    U[Usuário: run.sh ou interface web] --> H
    subgraph H[Harness]
        direction TB
        P[Prompt da tarefa + AGENTS.md]
        PL{Plataforma}
        PL --> OC[OpenCode<br/>opencode.json: negação por padrão]
        PL --> HE[Hermes Agent<br/>guarda_hermes.py: lista de permissão]
    end
    M[(Modelo<br/>Groq gpt-oss-20b, padrão<br/>ou Ollama qwen3:8b)] <--> OC
    M <--> HE
    OC --> S
    HE --> S
    subgraph S[Pipeline de scripts determinísticos]
        direction TB
        T1[T1 Validação<br/>validar_planilha.py] --> T2[T2 Limpeza<br/>limpar_vendas.py]
        T2 --> T3[T3 KPIs<br/>calcular_kpis.py]
        T3 --> T4[T4 Gráficos<br/>gerar_graficos.py]
        T4 --> T5[T5 Relatório<br/>gerar_relatorio.py]
    end
    D[(dados/vendas.csv<br/>somente leitura)] --> T1
    S --> O[(saidas/)]
    O --> V[Verificadores independentes<br/>verificar_*.py]
    V --> A[Aprovação humana<br/>aprovar_relatorio.py]
    O --> E[(evidencias/<br/>logs, métricas, cópias das saídas)]
```

| Camada | Componentes | Papel |
| --- | --- | --- |
| Entrada | `dados/vendas.csv`, `scripts/gerar_dados_teste.py`, `casos/` | Planilha real ou gerada por caso de teste; o agente não pode alterá-la (hash conferido pelo `run.sh`) |
| Orquestração | `run.sh`, `web/servidor.py` | Prepara cada caso, chama a plataforma, coleta evidências e métricas; no modo encadeado (`-e`), a saída de uma tarefa é a entrada da próxima |
| Agente | OpenCode ou Hermes Agent + modelo | Interpreta o prompt, executa os comandos permitidos e responde copiando as linhas dos scripts |
| Ferramentas | `scripts/validar_planilha.py`, `limpar_vendas.py`, `calcular_kpis.py`, `gerar_graficos.py`, `gerar_relatorio.py` | Fazem todo o trabalho numérico, com regras fixas e documentadas |
| Segurança | `opencode.json`, `hermes/config.yaml`, `scripts/guarda_hermes.py`, `AGENTS.md` | Negação por padrão, lista de comandos permitidos com expressões ancoradas, `fail_closed`, escrita só em `saidas/` |
| Verificação | `scripts/verificar_*.py`, `gabaritos/`, `scripts/testar_*.py` | Recalculam o resultado por outro caminho, comparam com gabaritos e testam as regras sem o modelo |
| Supervisão humana | `scripts/aprovar_relatorio.py` | Aprovação do relatório final vinculada ao hash do arquivo |
| Observabilidade | `scripts/coletar_metricas.py`, `scripts/comparar_plataformas.py`, `evidencias/` | Tokens, requisições, erros 429, bloqueios, duração e comparação entre plataformas |

| Tarefa | Entrada | Saída principal |
| --- | --- | --- |
| 1. Validação | `dados/vendas.csv` | `saidas/relatorio_qualidade.md` |
| 2. Limpeza | `dados/vendas.csv` + `saidas/relatorio_qualidade.md` | `saidas/vendas_limpas.csv`, `saidas/log_limpeza.md` |
| 3. KPIs | `saidas/vendas_limpas.csv` | `saidas/kpis.json` |
| 4. Gráficos | `saidas/kpis.json` | `saidas/graficos/*.png`, `saidas/graficos/dados_graficos.json` |
| 5. Relatório | `saidas/kpis.json`, `saidas/relatorio_qualidade.md`, `saidas/graficos/` | `saidas/relatorio_vendas.md` |

## Estrutura
- `AGENTS.md`: regras gerais dos agentes.
- `prompts/<tarefa>_plataformas.md`: instrução de cada tarefa, igual nas duas plataformas.
- `casos/<tarefa>.txt`: casos de teste de cada tarefa (preparo e arquivos esperados).
- `opencode.json`: modelo e permissões do OpenCode (negação por padrão).
- `hermes/config.yaml` e `scripts/guarda_hermes.py`: configuração do Hermes e guarda de comandos (lista de permissão). O bloco do modelo vem de `hermes/modelo_<provedor>.yaml`.
- `pyproject.toml`, `uv.lock` e `.python-version`: Python 3.12 e dependências, gerenciados pelo uv.
- `docker/` e `docker-compose*.yml`: execução em containers.
- `scripts/`: scripts das tarefas, gerador de dados de teste, coleta de métricas e testes.
- `scripts/calcular_kpis.py`, `scripts/verificar_kpis.py`, `scripts/testar_kpis.py`: cálculo, verificação independente e testes offline da Tarefa 3.
- `prompts/tarefa3_kpis_plataformas.md` e `casos/tarefa3_kpis.txt`: instrução e casos da Tarefa 3.
- `scripts/gerar_graficos.py`, `scripts/verificar_graficos.py`, `scripts/testar_graficos.py`: geração, verificação independente e testes offline da Tarefa 4.
- `prompts/tarefa4_graficos_plataformas.md` e `casos/tarefa4_graficos.txt`: instrução e casos da Tarefa 4.
- `scripts/gerar_relatorio.py`: geração determinística do relatório executivo da Tarefa 5.
- `scripts/verificar_numeros.py`: verificação independente de números, recomendações, imagens e aprovação.
- `scripts/aprovar_relatorio.py`: registro da aprovação humana vinculada ao hash do relatório.
- `scripts/testar_relatorio.py`: testes offline da Tarefa 5.
- `prompts/tarefa5_relatorio_plataformas.md`: instrução da Tarefa 5 para OpenCode e Hermes.
- `casos/tarefa5_relatorio.txt`: casos de execução da Tarefa 5.
- `gabaritos/`: resultado esperado da limpeza (Tarefa 2) em cada caso.
- `dados/`: planilha de entrada, somente leitura durante as execuções. `saidas/`: tudo que os agentes produzem.
- `evidencias/<plataforma>/<tarefa>/<caso>_<data>/` e `evidencias/resumos/`: registros de cada execução.
- `docs/`: documentação por tarefa. `docs/comparacao_plataformas.md` (e `docs/img/`) é gerado por `scripts/comparar_plataformas.py`. `docs/interface_web.md` descreve a interface.
- `web/servidor.py` e `web/index.html`: interface que recebe uma planilha e mostra os agentes trabalhando (ver "Interface web").

## Casos de teste
A mesma numeração vale para todas as tarefas:

| Caso | Situação |
| --- | --- |
| `caso1` | Duplicatas e datas inválidas |
| `caso2` | Vários problemas nos dados |
| `caso3` | Arquivo vazio |
| `caso4` | Planilha sem erros |

## Rodar com Docker (recomendado)
O padrão é o **GroqCloud** (`openai/gpt-oss-20b`). Só é preciso Docker com Compose v2 e uma chave gratuita do Groq: não é preciso instalar Python, OpenCode nem Hermes no computador.

Serviços: `app` (uv, Python 3.12, OpenCode e Hermes) e `web` (a interface, com a mesma imagem do `app`). Os serviços `ollama` e `ollama-pull` só são usados com o Ollama (ver "Usar o Ollama (opcional)").

> **Situação dos testes:** foram verificados o build da imagem `app`, as ferramentas dentro dela, os testes offline, a simulação (`-n`) e as execuções com o **Groq** nas duas plataformas (as de `docs/comparacao_plataformas.md`). Com o **Ollama**, as duas tentativas registradas (OpenCode, `qwen3:8b`) não concluíram: a execução local **não está validada**. O uso de GPU **não foi testado**. Para a interface web, ver o que foi testado em `docs/interface_web.md`.

### Requisitos
- Docker com Compose v2.
- Chave de API do Groq: crie em https://console.groq.com/keys.
- No Windows, use o WSL2 e clone o repositório dentro dele.

### Passos
    cp .env.example .env            # e coloque a chave em GROQ_API_KEY
    docker compose build app
    docker compose run --rm --no-deps app -t tarefa1_validacao -c caso1     # um teste rápido
    docker compose run --rm --no-deps app     # todas as tarefas: primeiro no OpenCode, depois no Hermes

O `--no-deps` impede que o Compose suba o Ollama, que não é usado com o Groq. Os argumentos depois de `app` vão para o `run.sh` (`docker compose run --rm --no-deps app -h` lista as opções).

O `.env` é obrigatório: sem ele, os scripts caem no Ollama. Variáveis definidas no ambiente têm prioridade sobre o `.env`.

No Linux, se `id -u` ou `id -g` não for `1000`, defina `HOST_UID` e `HOST_GID` no `.env` antes do build, para os arquivos gerados ficarem com o seu usuário.

### Limites do Groq
No plano gratuito, o `openai/gpt-oss-20b` tem limite de 8.000 tokens por minuto. Por isso o `run.sh` espera **70 s entre execuções** (mude com `-s <segundos>`) e as plataformas repetem a requisição quando recebem o erro 429. Uma rodada completa (5 tarefas × 4 casos × 2 plataformas) leva pouco mais de uma hora. O limite por caso no Hermes é de 300 s.

## Interface web
Envia uma planilha (`.csv` ou `.xlsx`), roda as 5 tarefas em sequência com a plataforma escolhida e mostra o trabalho do agente ao vivo: cada comando e sua saída, as respostas do modelo, os bloqueios da permissão (OpenCode) ou da guarda (Hermes), as esperas pelo limite do Groq e o resultado de cada etapa. No fim, mostra o relatório, os gráficos e a planilha limpa, e pede a aprovação humana do relatório.

    docker compose build app        # se ainda não tiver a imagem
    docker compose up web           # abra http://localhost:8000

- O provedor é o do `.env` (`PROVEDOR`). Com o Groq, o serviço `web` não depende do Ollama. Com o Ollama, suba antes o modelo: `docker compose up -d ollama-pull`.
- Por baixo, a interface chama `./run.sh -e -p <plataforma>` (modo **encadeado**: sem preparo, cada tarefa lê o que a anterior gravou e a cadeia para na primeira tarefa que falhar). Cada execução gera evidências normais, em `evidencias/<plataforma>/<tarefa>/planilha_<data>/`.
- A interface **substitui `dados/vendas.csv` e esvazia `saidas/`**, como o `run.sh` faz a cada caso. Roda uma execução por vez.
- **Reproduzir execução gravada** mostra os eventos de uma execução que já está nas evidências, sem chamar o modelo. Serve de plano B se o limite do Groq derrubar uma demonstração ao vivo.
- O servidor (`web/servidor.py`) só usa a biblioteca padrão do Python, mascara IDs de organização e chaves antes de enviar qualquer texto ao navegador e só fica acessível nesta máquina (`127.0.0.1:8000`).
- Detalhes (arquitetura, eventos, API, controles e limitações): `docs/interface_web.md`.

## Rodar sem Docker
Em Linux ou macOS:

    ./setup.sh                      # uv + Python 3.12 (.venv), OpenCode, Hermes + plugin do Groq, .env
    # coloque a chave em GROQ_API_KEY no .env (confira PROVEDOR=groq)
    ./run.sh -t tarefa1_validacao -c caso1
    ./run.sh -h                     # todas as opções

## Usar o Ollama (opcional)
Alternativa para rodar o modelo localmente, sem chave e sem limite de tokens. **Ainda não validada:** as duas tentativas registradas não concluíram.

No `.env`, defina `PROVEDOR=ollama`. Requisitos extras: pelo menos 10 GB de RAM livres (até 8 GB para o Ollama, mais o `app`; no Docker Desktop, aumente também o limite de memória dele) e cerca de 25 GB de disco (estimativa: imagens e modelo).

Com Docker, rode **sem** o `--no-deps`, para o Compose subir o Ollama e baixar o modelo:

    docker compose build
    docker compose run --rm app -t tarefa1_validacao -c caso1
    docker compose down             # desliga o Ollama (o modelo continua salvo no volume)

A primeira execução baixa a imagem do Ollama e o modelo, então demora. Em CPU, cada caso pode levar vários minutos; o limite por caso no Hermes é de 600 s.

Sem Docker, com o [Ollama](https://ollama.com) instalado, inicie o servidor com o mesmo contexto usado pelo projeto (se ele já roda como serviço, defina essas variáveis no serviço e reinicie-o):

    OLLAMA_CONTEXT_LENGTH=65536 OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q4_0 ollama serve
    ollama pull qwen3:8b            # em outro terminal
    ./run.sh -t tarefa1_validacao -c caso1

### GPU (opcional, só com Ollama)
O padrão é CPU. Para usar GPU, descomente **uma** das linhas `COMPOSE_FILE` no `.env`:

| GPU | Arquivo extra | Requisito no host |
| --- | --- | --- |
| NVIDIA | `docker-compose.nvidia.yml` | NVIDIA Container Toolkit |
| AMD | `docker-compose.amd.yml` | Linux com driver `amdgpu` (`/dev/kfd` e `/dev/dri`) |

Também dá para passar na linha de comando: `docker compose -f docker-compose.yml -f docker-compose.nvidia.yml run --rm app`.

### Modelo e memória
| Variável (`.env`) | Padrão | Observação |
| --- | --- | --- |
| `OLLAMA_MODEL` | `qwen3:8b` | Já declarados no `opencode.json`: `qwen3:8b`, `qwen3:4b` e `qwen2.5:7b-instruct`. Outro modelo precisa ser incluído lá |
| `OLLAMA_CONTEXT_LENGTH` | `65536` | O Hermes exige pelo menos 64.000. Se mudar, ajuste também `limit.context` no `opencode.json` |
| `OLLAMA_MEM_LIMIT` | `8g` | Limite de memória do container do Ollama |
| `OLLAMA_KV_CACHE_TYPE` | `q4_0` | Reduz a memória do contexto; `q8_0` usa mais memória e preserva melhor a qualidade |

O consumo do `qwen3:8b` com esse contexto **ainda não foi medido**; a estimativa fica no limite dos 8 GB. Para conferir, com o Ollama no ar: `docker compose exec ollama ollama ps` (mostra o tamanho do modelo e se está em CPU ou GPU) e `docker stats`. Se faltar memória, use `OLLAMA_MODEL=qwen2.5:7b-instruct` ou aumente `OLLAMA_MEM_LIMIT`.

## Testes sem o modelo
    uv run python scripts/testar_guarda.py       # política de comandos do Hermes (35 testes)
    uv run python scripts/testar_limpeza.py      # Tarefa 2 (12 testes)
    uv run python scripts/testar_kpis.py         # Tarefa 3 (12 testes)
    uv run python scripts/testar_graficos.py     # Tarefa 4 (10 testes)
    uv run python scripts/testar_relatorio.py    # Tarefa 5 e pipeline das Tarefas 1 a 4 (9 testes)

Última conferência: 78/78 testes passaram. Os testes gravam arquivos temporários em `saidas/testes_*/`, que não devem ser versionados.

Com Docker:

    docker compose run --rm --no-deps --entrypoint python3 app scripts/testar_guarda.py
    docker compose run --rm --no-deps app -n     # simulação: lista o que seria executado

## Comparação entre plataformas
`docs/comparacao_plataformas.md` e os gráficos em `docs/img/` são gerados a partir de `evidencias/resumos/` e das pastas de evidência. Depois de rodar novos casos:

    docker compose run --rm --no-deps --entrypoint python3 app scripts/comparar_plataformas.py --graficos

Entram só as execuções dos casos de teste com o Groq que têm pasta de evidência (a mais recente de cada combinação). As execuções da interface web ficam de fora.

## Regras
O agente só lê `dados/` e `saidas/`, e só grava em `saidas/`. Já o `run.sh`, a cada caso, esvazia `saidas/` e recria a planilha em `dados/`; a interface web faz o mesmo com a planilha enviada. Por isso, não versione o que ficar em `dados/` e `saidas/` depois de uma execução. A exceção são os arquivos que já estão no repositório nessas pastas: são um **exemplo de referência** de uma execução completa (entrada e saídas das 5 tarefas). Os registros de cada execução ficam em `evidencias/`. Nunca versione o `.env`.

## Tecnologias

| Tecnologia | Versão registrada | Uso no projeto |
| --- | --- | --- |
| [OpenCode](https://opencode.ai) | v2.4.1 | Plataforma de agente 1 |
| [Hermes Agent](https://hermes-agent.nousresearch.com) (Nous Research) | v0.23.4 | Plataforma de agente 2 |
| GroqCloud, modelo `openai/gpt-oss-20b` | provedor groq 1.0.0 | Modelo padrão, usado em todas as execuções registradas |
| [Ollama](https://ollama.com), modelo `qwen3:8b` | — | Modelo local opcional (execução ainda não validada) |
| Python | 3.12.16 | Scripts das tarefas, verificadores, testes e servidor web |
| pandas, matplotlib, openpyxl | ver `uv.lock` | Limpeza e verificação, gráficos e leitura de `.xlsx` |
| [uv](https://docs.astral.sh/uv/) | 0.13.10 | Ambiente e dependências Python |
| Docker e Docker Compose v2 | — | Execução em containers (CPU, NVIDIA ou AMD) |
| Bash | — | `run.sh`, `setup.sh` e scripts auxiliares |
| HTML, JavaScript, `http.server` (biblioteca padrão) | — | Interface web (`web/`) |

As versões vêm de `evidencias/versoes.txt`, gerado por `scripts/registrar_versoes.sh` a cada execução.

## Equipe e contribuições

> Levantado a partir do histórico de commits. **Revisar e completar antes da entrega.**

| Integrante | GitHub | Principais contribuições |
| --- | --- | --- |
| Yan Campêlo das Chagas | [@yanchagas04](https://github.com/yanchagas04) | Infraestrutura do harness (`run.sh`, `setup.sh`, uv, Docker Compose, suporte ao Ollama); Tarefa 1 (validação) e sua documentação; troca do OpenClaw pelo Hermes e ajustes da guarda (timeout, 429, encerramento do gateway); documentação da Tarefa 2; execuções no Groq e `comparar_plataformas.py`; interface web |
| Matheus Oliveira | [@radonix](https://github.com/radonix) | Tarefa 4 (gráficos: geração, verificação e testes); Tarefa 5 (relatório executivo, verificação de números e aprovação humana); execuções das Tarefas 4 e 5 no Docker com OpenCode e Hermes; ajustes na guarda e no `opencode.json`; revisão e merge dos PRs |
| Danilo Santana | [@DSantana04](https://github.com/DSantana04) | Tarefa 3 (cálculo, verificação e testes dos KPIs), evidências e documentação; correção do prompt e das regras do OpenCode na Tarefa 2 |
| Vini O. | [@vfdeoliveira1](https://github.com/vfdeoliveira1) | Início da Tarefa 2 (limpeza e padronização): `limpar_vendas.py`, `verificar_limpeza.py`, `testar_limpeza.py`, gerador de dados de teste e gabaritos |

## Referências
- OpenCode, documentação: https://opencode.ai/docs
- Hermes Agent, documentação: https://hermes-agent.nousresearch.com
- GroqCloud, modelos: https://console.groq.com/docs/models
- GroqCloud, limites de uso: https://console.groq.com/docs/rate-limits
- Ollama, documentação: https://github.com/ollama/ollama/tree/main/docs
- Qwen3 no Ollama: https://ollama.com/library/qwen3
- pandas, documentação: https://pandas.pydata.org/docs/
- matplotlib, documentação: https://matplotlib.org/stable/
- uv, documentação: https://docs.astral.sh/uv/
- Docker Compose, documentação: https://docs.docker.com/compose/
- Documentação de cada tarefa, com referências específicas: `docs/tarefa1_validacao.md`, `docs/tarefa2_limpeza.md`, `docs/tarefa3_kpis.md`
