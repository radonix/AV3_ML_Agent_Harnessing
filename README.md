# AV3 — Agent Harness Engineering

Agentes em sequência para gerar relatórios de vendas (a saída de um é a entrada do próximo), executados e comparados em duas plataformas, **OpenCode** e **Hermes Agent**, com o modelo `qwen3:8b` rodando localmente no **Ollama** (padrão). O `openai/gpt-oss-20b` no GroqCloud continua disponível como opção. Em todas as tarefas, o modelo só coordena: contagens e correções vêm de scripts em pandas.

Há duas formas de rodar: pela linha de comando (`run.sh`, com os casos de teste) ou pela **interface web** (`web/`), em que se envia uma planilha e se acompanha o agente trabalhando.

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
Serviços: `ollama` (modelo), `app` (uv, Python 3.12, OpenCode e Hermes) e `web` (a interface, com a mesma imagem do `app`). Um quarto, `ollama-pull`, só baixa o modelo e encerra. Não é preciso instalar Python, OpenCode, Hermes nem Ollama no computador.

> **Situação dos testes:** foram verificados o build da imagem `app`, as ferramentas dentro dela, os testes da guarda, a simulação (`-n`) e as execuções com o **Groq** nas duas plataformas (as de `docs/comparacao_plataformas.md`). Com o **Ollama**, as duas tentativas registradas (OpenCode, `qwen3:8b`) não concluíram: a execução local **não está validada**. O uso de GPU **não foi testado**. Para a interface web, ver o que foi testado em `docs/interface_web.md`.

### Requisitos
- Docker com Compose v2.
- Pelo menos 10 GB de RAM livres (até 8 GB para o Ollama, mais o `app`). No Docker Desktop, aumente também o limite de memória dele.
- Cerca de 25 GB de disco (estimativa: imagens e modelo).
- No Windows, use o WSL2 e clone o repositório dentro dele.

### Passos
    cp .env.example .env            # opcional com Ollama: sem .env, valem os padrões
    docker compose build
    docker compose run --rm app -t tarefa1_validacao -c caso1     # um teste rápido
    docker compose run --rm app     # todas as tarefas: primeiro no OpenCode, depois no Hermes
    docker compose down             # desliga o Ollama (o modelo continua salvo no volume)

Os argumentos depois de `app` vão para o `run.sh` (`docker compose run --rm app -h` lista as opções). A primeira execução baixa a imagem do Ollama e o modelo, então demora. Em CPU, cada caso pode levar vários minutos; o limite por caso no Hermes é de 600 s.

No Linux, se `id -u` ou `id -g` não for `1000`, defina `HOST_UID` e `HOST_GID` no `.env` antes do build, para os arquivos gerados ficarem com o seu usuário.

### GPU (opcional)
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

## Interface web
Envia uma planilha (`.csv` ou `.xlsx`), roda as 5 tarefas em sequência com a plataforma escolhida e mostra o trabalho do agente ao vivo: cada comando e sua saída, as respostas do modelo, os bloqueios da permissão (OpenCode) ou da guarda (Hermes), as esperas pelo limite do Groq e o resultado de cada etapa. No fim, mostra o relatório, os gráficos e a planilha limpa, e pede a aprovação humana do relatório.

    docker compose build app        # se ainda não tiver a imagem
    docker compose up web           # abra http://localhost:8000

- O provedor é o do `.env` (`PROVEDOR`). Com Groq, o Ollama não é iniciado: o serviço `web` não depende dele. Com Ollama, suba antes o modelo: `docker compose up -d ollama-pull`.
- Por baixo, a interface chama `./run.sh -e -p <plataforma>` (modo **encadeado**: sem preparo, cada tarefa lê o que a anterior gravou e a cadeia para na primeira tarefa que falhar). Cada execução gera evidências normais, em `evidencias/<plataforma>/<tarefa>/planilha_<data>/`.
- A interface **substitui `dados/vendas.csv` e esvazia `saidas/`**, como o `run.sh` faz a cada caso. Roda uma execução por vez.
- **Reproduzir execução gravada** mostra os eventos de uma execução que já está nas evidências, sem chamar o modelo. Serve de plano B se o limite do Groq derrubar uma demonstração ao vivo.
- O servidor (`web/servidor.py`) só usa a biblioteca padrão do Python, mascara IDs de organização e chaves antes de enviar qualquer texto ao navegador e só fica acessível nesta máquina (`127.0.0.1:8000`).
- Detalhes (arquitetura, eventos, API, controles e limitações): `docs/interface_web.md`.

## Rodar sem Docker
Em Linux ou macOS, com o [Ollama](https://ollama.com) instalado. Inicie o servidor com o mesmo contexto usado pelo projeto:

    OLLAMA_CONTEXT_LENGTH=65536 OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q4_0 ollama serve

Se o Ollama já roda como serviço, defina essas variáveis no serviço e reinicie-o. Em outro terminal:

    ollama pull qwen3:8b
    ./setup.sh                      # uv + Python 3.12 (.venv), OpenCode, Hermes + plugin do Groq, .env
    ./run.sh -t tarefa1_validacao -c caso1
    ./run.sh -h                     # todas as opções

## Usar o Groq
Defina `PROVEDOR=groq` e `GROQ_API_KEY` (console.groq.com/keys) no `.env`. O `run.sh` passa a esperar 70 s entre execuções, por causa dos limites do Groq. Com Docker, os serviços do Ollama continuam sendo iniciados; para pular essa etapa:

    docker compose run --rm --no-deps app -t tarefa1_validacao -c caso1

Os documentos em `docs/` e as evidências já versionadas descrevem execuções feitas com o Groq.

## Testes sem o modelo
    uv run python scripts/testar_limpeza.py
    uv run python scripts/testar_guarda.py

Com Docker:

    docker compose run --rm --no-deps --entrypoint python3 app scripts/testar_guarda.py
    docker compose run --rm --no-deps app -n     # simulação: lista o que seria executado

## Comparação entre plataformas
`docs/comparacao_plataformas.md` e os gráficos em `docs/img/` são gerados a partir de `evidencias/resumos/` e das pastas de evidência. Depois de rodar novos casos:

    docker compose run --rm --no-deps --entrypoint python3 app scripts/comparar_plataformas.py --graficos

Entram só as execuções dos casos de teste com o Groq que têm pasta de evidência (a mais recente de cada combinação). As execuções da interface web ficam de fora.

## Regras
O agente só lê `dados/` e `saidas/`, e só grava em `saidas/`. Já o `run.sh`, a cada caso, esvazia `saidas/` e recria a planilha em `dados/`; a interface web faz o mesmo com a planilha enviada. Por isso, não versione o que ficar em `dados/` e `saidas/` depois de uma execução. Nunca versione o `.env`.
