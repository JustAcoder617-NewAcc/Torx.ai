
# ☄️ Torx.ai

## Sua inteligência artificial local para programação, raciocínio e conversação

O **Torx** é um projeto de inteligência artificial desenvolvido pela **Torx Company**, com o objetivo de oferecer um
assistente inteligente, versátil e acessível, com foco em programação, resolução de problemas, matemática e conversação.

Construído sobre modelos de linguagem executados pelo [Ollama](https://ollama.com/), o Torx busca oferecer uma
experiência de IA local, permitindo que o usuário execute seu próprio assistente sem depender obrigatoriamente de
serviços de IA na nuvem.

Porém não existe apenas o Torx: Agora também temos o **Torx-Code**! Seu novo agente de IA do ecossistema Torx.ai, que
consegue escrever coisas e programar o que você pedir!

---

## 🧠 Sobre o projeto

O Torx foi idealizado para ser mais do que um chatbot convencional.

Seu objetivo é funcionar como um assistente capaz de:

- Auxiliar no desenvolvimento de software.
- Escrever, explicar e corrigir códigos.
- Identificar possíveis erros de programação.
- Resolver problemas matemáticos.
- Responder perguntas e manter conversas coerentes.
- Auxiliar em tarefas gerais.
- Evoluir futuramente com ferramentas, automações e agentes especializados.

## 💻 Torx-Code — Agente de Programação

O *Torx-Code* é um agente de inteligência artificial especializado em desenvolvimento de software, inspirado em
ferramentas como o OpenCode.

Integrado ao ecossistema Torx.ai, utiliza o próprio Torx como inteligência central para interpretar instruções, analisar
arquivos e desenvolver soluções diretamente no workspace do usuário.

Seu objetivo é atuar como um assistente de programação capaz de auxiliar na criação de funcionalidades, refatoração,
correção de bugs e desenvolvimento de aplicações através de comandos em linguagem natural.

## 🚧 Status do desenvolvimento

O Torx-Code ainda está em desenvolvimento ativo. Suas funcionalidades, arquitetura e capacidades estão em constante
evolução. Algumas funcionalidades podem estar incompletas, sofrer alterações ou ainda não estar disponíveis.

A proposta é evoluir gradualmente para um agente de programação cada vez mais autônomo, versátil e integrado ao ambiente
de desenvolvimento.

Mais do que sugerir código, o Torx-Code busca transformar suas ideias em implementações reais.

---

## 🧩 Aplicações

O repositório contém duas aplicações de terminal, além do launcher `TorxApp`.

### Torx-Chat — `Torx_Chat/torx_chat.py`

Chatbot no terminal, com interface Textual, que conversa com o Ollama via `POST /api/chat` em streaming. Na
inicialização ele verifica a conexão com `GET /api/tags` e avisa caso o modelo configurado não esteja instalado.

| Comando | Ação |
| --- | --- |
| `/help` | Mostra a lista de comandos |
| `/clear` | Limpa a tela do chat |
| `/reset` | Apaga o histórico da conversa |
| `/model` | Mostra o modelo em uso |
| `/exit`, `/quit`, `exit`, `quit` | Encerra a aplicação |

Atalhos: `Ctrl+C` sai, `Ctrl+L` limpa a tela e `Ctrl+R` reseta a conversa.

Falhas temporárias do modelo (conexão recusada, timeout, HTTP 408/429/500/502/503/504 ou stream interrompido) não
encerram a resposta: a requisição é repetida até `CHAT_MAX_RETRIES` vezes, com espera crescente
(`CHAT_RETRY_BACKOFF`), e a mensagem do usuário continua no histórico. Erros definitivos, como `404` de modelo
inexistente, são exibidos na hora.

### Torx-Code — `Torx_Coder/torx_coder.py`

Agente de programação no terminal. O workspace é o diretório de onde a aplicação é executada (`Path.cwd()`), e o agente
só acessa caminhos relativos dentro dele. Cada tarefa é resolvida em um loop com no máximo `MAX_ITERATIONS` iterações
(padrão 10), no qual o modelo escolhe ferramentas, recebe o resultado e continua até concluir.

Duas proteções do loop mantêm a tarefa viva sem consumir todas as iterações à toa:

- **Falhas temporárias do modelo** (conexão recusada, timeout, HTTP 408/429/500/502/503/504 ou corpo truncado) são
  repetidas até `AGENT_MAX_RETRIES` vezes com espera crescente (`AGENT_RETRY_BACKOFF`). Erros definitivos, como `404` de
  modelo inexistente, falham imediatamente.
- **Chamadas idênticas de ferramenta** repetidas sem progresso não são executadas de novo: o modelo recebe um erro
  explicando a repetição e pedindo outra estratégia. Se ele insistir, a tarefa é interrompida com uma mensagem clara.

Quando o modelo encerra a resposta apenas anunciando o que faria ("vou criar o arquivo", "I will create the file") sem
ter chamado nenhuma ferramenta, o agente envia uma instrução interna pedindo a execução direta e dá ao modelo uma nova
chance. Essa instrução é temporária: sai do histórico antes do turno seguinte.

As requisições ao modelo são feitas em streaming (`POST /api/chat` com `stream: true`). Quando o modelo devolve
raciocínio (`thinking`, `reasoning` ou `reasoning_content`), ele aparece na interface em tempo real sob o cabeçalho `🧠
TORX THINKING`, antes da resposta final.

| Comando | Ação |
| --- | --- |
| `/help` | Mostra a lista de comandos |
| `/clear` | Limpa o chat e reseta o histórico do agente |
| `/files` | Atualiza e lista os arquivos do workspace |
| `/refresh` | Atualiza o explorador de arquivos |
| `/exit`, `/quit`, `exit` | Encerra a aplicação |

Atalhos: `Ctrl+C` sai, `Ctrl+L` limpa o chat e `Ctrl+R` atualiza a lista de arquivos.

Ferramentas expostas ao agente:

- Leitura e exploração: `list_files`, `list_directory`, `read_file`, `read_lines`, `search_files`, `search_content`,
  `inspect_file`, `tree_directory`.
- Escrita e organização: `write_file`, `edit_file`, `delete_file`, `create_directory`, `rename_file`, `copy_file`,
  `move_file`.
- Verificação e metadados: `check_python`, `get_file_info`, `get_file_hash`, `compare_files`, `count_lines`.

> Todas as ferramentas acima são executadas por `Torx_Coder/workspace.py`. Os caminhos são relativos à raiz do workspace
> e validados antes de qualquer operação.

O agente também bloqueia acesso a diretórios como `.git`, `.venv` e `__pycache__`, a arquivos sensíveis (`.env`, chaves
e certificados) e a links simbólicos, e não executa código nem comandos de sistema.

---

## ⚙️ Tecnologia

Atualmente, o Torx utiliza:

| Tecnologia | Função |
| --- | --- |
| Ollama | Execução local dos modelos de IA |
| Qwen2.5 | Modelo de linguagem do chatbot (`qwen2.5:3b`) |
| LFM3 | Modelo base do agente no Modelfile `Torx_Coder_Configs` (`lfm3`), usado por `Torx-Coder:latest` |
| Qwen2.5-Coder | Modelo padrão do agente nas interfaces quando nem `AGENT_MODEL` nem `LLM_MODEL` são definidos (`qwen2.5-coder:3b`) |
| Modelfile | Personalidade e parâmetros padrão dos modelos criados no Ollama |
| Python 3 + Textual/Rich | Interface de terminal do Torx-Chat e do Torx-Code |
| python-dotenv | Leitura das configurações do arquivo `.env` |
| requests | Comunicação com a API HTTP do Ollama |

O modelo pode ser executado localmente, sem necessidade de enviar cada conversa para um serviço externo de IA.

---

## 🚀 Instalação

### 1. Instale o Ollama

Baixe e instale:

<https://ollama.com/download>

### 2. Baixe os modelos

```bash
ollama pull qwen2.5:3b
ollama pull qwen2.5-coder:3b
ollama pull lfm3
```

O `qwen2.5:3b` é a base do chatbot e o `lfm3` é a base do Modelfile do agente (`Torx_Coder_Configs`), usada para criar
o `Torx-Coder:latest` no passo 5. O `qwen2.5-coder:3b` é o modelo padrão das interfaces do Torx-Code, usado quando
nem `AGENT_MODEL` nem `LLM_MODEL` são definidos.

### 3. Clone o repositório

```bash
git clone https://github.com/JustAcoder617-NewAcc/Torx.ai.git
```

Entre na pasta:

```bash
cd Torx.ai
```

### 4. Instale as dependências Python

As interfaces do Torx-Chat e do Torx-Code são aplicações de terminal escritas em Python (Textual/Rich) e não rodam
apenas com o Ollama.

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 5. Crie o modelo Torx

Crie o modelo do Chatbot:

```bash
cd Torx_Configs
ollama create Torx.ai:latest -f Torx_Configs
```

Depois o modelo do Agente:

```bash
ollama create Torx-Coder:latest -f Torx_Coder_Configs
```

Volte para a raiz do projeto antes dos próximos passos:

```bash
cd ..
```

> O passo 5 é opcional para as interfaces de terminal: elas chamam o modelo indicado em `LLM_MODEL` (Torx-Chat) e
> `AGENT_MODEL` (Torx-Code), cujos padrões no `.env.example` são `qwen2.5:3b` e `qwen2.5-coder:3b` — os modelos base
> baixados no passo 2. Para usar nas interfaces os modelos criados aqui, defina `LLM_MODEL=Torx.ai:latest` e
> `AGENT_MODEL=Torx-Coder:latest` no `.env` do passo 6. Sem isso, os modelos criados só são usados com `ollama run`.

### 6. Configure o arquivo `.env`

Crie um arquivo `.env` na raiz do projeto. As aplicações leem esse arquivo: o Torx-Chat **não inicia sem** `LLM_MODEL`
e `AGENT_SYSTEM_PROMPT_CHATBOT`, enquanto o Torx-Code usa os valores padrão da tabela quando o arquivo não existe. O
Torx-Code também aceita um `.env` em `Torx_Coder/`, usado apenas quando o da raiz não existe.

```bash
LLM_PROVIDER=ollama
LLM_MODEL=qwen2.5:3b
AGENT_MODEL=qwen2.5-coder:3b
OLLAMA_BASE_URL=http://localhost:11434
CHATBOT_NAME=Torx AI
AGENT_SYSTEM_PROMPT_CHATBOT=Você é o Torx, um assistente de IA local.
AGENT_SYSTEM_PROMPT=Você é o Torx-Coder, agente de programação da Torx Company.
TEMPERATURE=0.2
MAX_TOKENS=2048
MAX_ITERATIONS=10
AGENT_NUM_CTX=4096
AGENT_MAX_CONTEXT_CHARS=9216
CHAT_NUM_CTX=2048
CHAT_MAX_CONTEXT_CHARS=4608
AGENT_MAX_RETRIES=2
AGENT_RETRY_BACKOFF=1.0
CHAT_MAX_RETRIES=2
CHAT_RETRY_BACKOFF=1.0
```

O arquivo `.env.example` versionado no repositório lista todas as variáveis com os valores padrão; copie-o
(`cp .env.example .env`) e ajuste o que precisar.

Uma variável definida com valor vazio (`TEMPERATURE=`, `MAX_ITERATIONS=`) conta como não definida e
usa o padrão da tabela, igual ao `AgentCore`; só as variáveis obrigatórias (`LLM_MODEL` e
`AGENT_SYSTEM_PROMPT_CHATBOT` no Torx-Chat) continuam exigindo um valor.
Uma variável definida com valor vazio (`TEMPERATURE=`, `MAX_ITERATIONS=`) conta como não definida e usa o padrão da
tabela, igual ao `AgentCore`; só as variáveis obrigatórias (`LLM_MODEL` e `AGENT_SYSTEM_PROMPT_CHATBOT` no Torx-Chat)
continuam exigindo um valor.

| Variável | Usada por | Padrão | Observações |
| --- | --- | --- | --- |
| `LLM_PROVIDER` | Torx-Chat / Torx-Code | `ollama` | Qualquer valor diferente de `ollama` encerra a aplicação com erro. |
| `LLM_MODEL` | Torx-Chat / Torx-Code | — | Obrigatória no Torx-Chat; no Torx-Code serve de fallback para `AGENT_MODEL`. |
| `AGENT_MODEL` | Torx-Code | `qwen2.5-coder:3b` | Tem prioridade sobre `LLM_MODEL` no agente. |
| `OLLAMA_BASE_URL` | Torx-Chat / Torx-Code | `http://localhost:11434` | URL da API do Ollama. |
| `CHATBOT_NAME` | Torx-Chat | `Torx AI` | Nome exibido na interface e nas respostas. |
| `AGENT_SYSTEM_PROMPT_CHATBOT` | Torx-Chat | — | System prompt do chatbot, enviado em todas as requisições. Obrigatória. |
| `AGENT_SYSTEM_PROMPT_CHABOT` | Torx-Chat | — | Grafia legada aceita como fallback quando `AGENT_SYSTEM_PROMPT_CHATBOT` não existe. |
| `AGENT_SYSTEM_PROMPT` | Torx-Code | — | System prompt do agente, enviado como mensagem de sistema na primeira posição do histórico. Quando não existe, o agente usa o prompt interno padrão. |
| `TEMPERATURE` | Torx-Chat / Torx-Code | `0.7` / `0.2` | A mesma variável vale para as duas aplicações; os valores acima são os padrões usados quando ela não existe. Precisa estar entre 0 e 2. |
| `MAX_TOKENS` | Torx-Chat | `2048` | Enviado como `num_predict`; precisa ser positivo. |
| `MAX_ITERATIONS` | Torx-Code | `10` | Número máximo de iterações do loop do agente; precisa ser positivo. |
| `AGENT_NUM_CTX` | Torx-Code | `4096` | Janela de contexto (`num_ctx`) enviada ao Ollama em cada requisição. Precisa acompanhar o `num_ctx` do modelo em uso; o padrão é o do `Torx_Coder_Configs` e mantém a memória baixa em máquinas de 8 GB. Precisa ser positivo. |
| `AGENT_MAX_CONTEXT_CHARS` | Torx-Code | `9216` | Orçamento de caracteres do histórico enviado ao modelo. O padrão é derivado de `AGENT_NUM_CTX` (`num_ctx` × 3 caracteres por token × 75%), para o histórico nunca passar da janela do modelo e ser truncado pelo Ollama sem o agente saber. Ao ultrapassar, o agente compacta resultados antigos de ferramentas e descarta turnos antigos, nunca o turno atual; precisa ser positivo. |
| `CHAT_NUM_CTX` | Torx-Chat | `2048` | Janela de contexto (`num_ctx`) enviada ao Ollama em cada requisição, igual ao `AGENT_NUM_CTX` do Torx-Code. O padrão é o `num_ctx` do `Torx_Configs` (Modelfile do Torx-Chat); ao aumentar a janela, aumente `CHAT_MAX_CONTEXT_CHARS` na mesma proporção. Precisa ser positivo. |
| `CHAT_MAX_CONTEXT_CHARS` | Torx-Chat | `4608` | Orçamento de caracteres da conversa (inclui o system prompt). O padrão é derivado de `CHAT_NUM_CTX` (`num_ctx` × 3 caracteres por token × 75%), para a conversa nunca passar da janela do modelo e ser aparada pelo Ollama sem o chat saber. Ao ultrapassar, as mensagens mais antigas são descartadas, preservando as duas últimas; precisa ser positivo. |
| `AGENT_MAX_RETRIES` | Torx-Code | `2` | Quantas vezes uma requisição ao modelo é repetida depois de uma falha temporária (conexão recusada, timeout, HTTP 408/429/500/502/503/504). Erros definitivos, como 404 de modelo inexistente, não são repetidos; precisa ser inteiro e não negativo. |
| `AGENT_RETRY_BACKOFF` | Torx-Code | `1.0` | Espera em segundos antes da primeira retentativa; dobra a cada tentativa seguinte (`1.0`, `2.0`, ...). `0` desativa a espera, útil em testes; precisa ser numérico e não negativo. |
| `CHAT_MAX_RETRIES` | Torx-Chat | `2` | Quantas vezes a requisição do chat é repetida depois de uma falha temporária (conexão recusada, timeout, HTTP 408/429/500/502/503/504, stream interrompido). Erros definitivos, como 404 de modelo inexistente, não são repetidos; precisa ser inteiro e não negativo. |
| `CHAT_RETRY_BACKOFF` | Torx-Chat | `1.0` | Espera em segundos antes da primeira retentativa do chat; dobra a cada tentativa seguinte (`1.0`, `2.0`, ...). `0` desativa a espera, útil em testes; precisa ser numérico e não negativo. |

> No Torx-Chat o system prompt vem do `.env` e é enviado em todas as requisições. No Torx-Code o `.env` define a
> mensagem de sistema do histórico, que é enviada na primeira posição de cada requisição; sem `AGENT_SYSTEM_PROMPT`
> vale o prompt interno do agente. O `SYSTEM` do Modelfile continua valendo como padrão do modelo quando a
> requisição não envia mensagem de sistema. Os `PARAMETER` do Modelfile valem como padrão do modelo e só são
> sobrescritos pelas `options` enviadas na requisição.

### 7. Execute o Torx

Existem três formas de execução:

**Launcher `TorxApp`** (menu no terminal, escolha 1 para Chat e 2 para Coder):

```bash
./TorxApp
```

Também é possível passar a opção direto: `./TorxApp 1` ou `./TorxApp 2`.

**Torx-Chat** (chatbot no terminal):

```bash
python3 Torx_Chat/torx_chat.py
```

**Torx-Code** (agente de programação):

```bash
python3 -m Torx_Coder.torx_coder
```

O `TorxApp` é um binário já compilado, gerado a partir de `Run.c`, e apenas repassa a execução para os comandos Python
acima. Por isso as dependências do passo 4 e o `.env` do passo 6 são necessários em qualquer uma das formas.

O launcher chama `python3` pelo `PATH`, sem caminho absoluto. Ative o virtualenv do passo 4
(`source .venv/bin/activate`) antes de executar `./TorxApp`; caso contrário o processo filho falha com
`ModuleNotFoundError` nas dependências do projeto.

> O binário `TorxApp` versionado é um executável ELF (Linux). No Windows e no macOS, use diretamente os comandos
> `python3` acima.

```bash
gcc -O2 -o TorxApp Run.c
```

Também é possível conversar com o modelo criado no passo 5 sem a interface, direto pelo Ollama:

```bash
ollama run Torx.ai:latest
```

Pronto! Seu Torx estará funcionando localmente pelo terminal.

### 8. Rodando os testes

```bash
pip install pytest
python3 -m pytest -q
```

> Os testes validam o comportamento padrão do agente, inclusive o modelo resolvido quando `AGENT_MODEL` não está
> definido e a janela padrão de `AGENT_NUM_CTX`. Como `AgentCore` lê o `.env` da raiz, os valores desse arquivo
> (passo 6) passam a valer no processo de teste e os casos que comparam com o padrão falham: com o `.env` copiado do
> `.env.example`, falham quatro casos de `tests/test_agent_core.py` (`test_agent_core_attributes`,
> `test_request_model_posts_and_returns`, `test_agent_ignores_env_file_from_the_workspace` e
> `test_num_ctx_env_scales_the_default_context_budget`). Rode a suíte sem o `.env` da raiz ou sem `AGENT_MODEL`,
> `AGENT_NUM_CTX` e `AGENT_MAX_CONTEXT_CHARS` definidos.

---

## 🖥️ Requisitos

- Sistema operacional compatível com Ollama.
- Ollama instalado.
- Python 3.11 ou superior com `pip` (é o mínimo declarado em `requires-python` no `pyproject.toml`; a matriz de
compatibilidade do CI executa a suíte em Python 3.11, 3.12 e 3.13 e os demais workflows usam 3.13).
- Memória RAM suficiente para o modelo escolhido (o dono deste repo usa 8gb e roda o qwen2.5:3b liso com OOM killer as vezes).
- Espaço em disco para armazenar os modelos.

O desempenho depende do hardware e da quantização do modelo utilizado.

### 💻 Requisitos de Hardware

| Componente | Mínimo | Recomendado |
| --- | --- | --- |
| Memória RAM | 8 GB | 16 GB+ |
| CPU | x86_64, 4 núcleos, 4 threads, AVX2 desejável | x86_64 moderno, 6–8 núcleos, 12–16 threads, AVX2 |
| Espaço em disco (livre) | 5 GB | 20 GB+ |
| Tipo de armazenamento | HDD | SSD |

### 🖥️ Sistemas Operacionais

| Sistema | Mínimo | Recomendado |
| --- | --- | --- |
| Windows | Windows 10 22H2 | Windows 11 64-bit |
| Linux | Ubuntu 22.04 LTS | Ubuntu 24.04 LTS |
| macOS | macOS 13 | macOS 14+ |

---

## 🎯 Objetivos do projeto

O Torx está em desenvolvimento e possui planos de expansão.

Funcionalidades planejadas:

- [ ] Interface gráfica própria.
- [x] Interface de chat interativa.
- [ ] Memória persistente.
- [ ] Sistema de Skills.
- [ ] Integração com ferramentas externas.
- [ ] Sistema Multi-Agent.
- [x] Agente programador.
- [ ] Agente de pesquisa.
- [ ] Agente de revisão de código.
- [ ] Bob.Torx: um assis

---

## 🔮 Visão futura

A visão do Torx é construir uma inteligência artificial modular, capaz de trabalhar com diferentes modelos, utilizar
ferramentas externas e executar tarefas cada vez mais complexas.

O objetivo é transformar o Torx em um ecossistema de IA que combine conversação, programação, automação e agentes
inteligentes.

---

## 👨‍💻 Desenvolvedor

Torx Company

Desenvolvido por [@JustAcoder617-NewAcc](https://github.com/JustAcoder617-NewAcc).

---

## 📜 Licença

A licença do projeto ainda está sendo definida. Os termos de uso vigentes enquanto a licença não é publicada estão em
[`license.md`](license.md).

---

**Torx.ai — Pense. Crie. Resolve.** ☄️
