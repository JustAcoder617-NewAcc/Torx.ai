
# ☄️ Torx.ai

### Sua inteligência artificial local para programação, raciocínio e conversação.

O **Torx** é um projeto de inteligência artificial desenvolvido pela **Torx Company**, com o objetivo de oferecer um assistente inteligente, versátil e acessível, com foco em programação, resolução de problemas, matemática e conversação.

Construído sobre modelos de linguagem executados pelo [Ollama](https://ollama.com/), o Torx busca oferecer uma experiência de IA local, permitindo que o usuário execute seu próprio assistente sem depender obrigatoriamente de serviços de IA na nuvem.

Porém não existe apenas o Torx: Agora também temos o **Torx-Code**! Seu novo agente de IA do ecossistema Torx.ai, que consegue escrever coisas e programar o que você pedir!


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

# 💻 Torx-Code — Agente de Programação

O *Torx-Code* é um agente de inteligência artificial especializado em desenvolvimento de software, inspirado em ferramentas como o OpenCode.

Integrado ao ecossistema Torx.ai, utiliza o próprio Torx como inteligência central para interpretar instruções, analisar arquivos e desenvolver soluções diretamente no workspace do usuário.

Seu objetivo é atuar como um assistente de programação capaz de auxiliar na criação de funcionalidades, refatoração, correção de bugs e desenvolvimento de aplicações através de comandos em linguagem natural.

## 🚧 Status do desenvolvimento

O Torx-Code ainda está em desenvolvimento ativo. Suas funcionalidades, arquitetura e capacidades estão em constante evolução. Algumas funcionalidades podem estar incompletas, sofrer alterações ou ainda não estar disponíveis.

A proposta é evoluir gradualmente para um agente de programação cada vez mais autônomo, versátil e integrado ao ambiente de desenvolvimento.

Mais do que sugerir código, o Torx-Code busca transformar suas ideias em implementações reais.
---

## ⚙️ Tecnologia

Atualmente, o Torx utiliza:

| Tecnologia | Função |
|---|---|
| Ollama | Execução local dos modelos de IA |
| Qwen2.5 | Modelo de linguagem |
| Modelfile | Personalidade e parâmetros do Torx |

O modelo pode ser executado localmente, sem necessidade de enviar cada conversa para um serviço externo de IA.

---

## 🚀 Instalação

### 1. Instale o Ollama

Baixe e instale:

https://ollama.com/download

### 2. Baixe o modelo
```bash
ollama pull qwen2.5:3b
```
### 3. Clone o repositório

```bash
git clone https://github.com/JustAcoder617-NewAcc/Torx.ai.git
```

Entre na pasta:

```bash
cd Torx.ai
```

### 4. Crie o modelo Torx
Crie o modelo do Chatbot:
```bash
cd Torx_Configs
ollama create Torx.ai:latest -f Torx_Configs
```
Depois o modelo do Agente:
```bash
ollama create Torx-Coder:latest -f Torx_Coder_Configs
```

### 5. Execute o Torx

```bash
ollama run Torx.ai:latest
```

Pronto! Seu Torx estará funcionando localmente pelo terminal.

---

## 🖥️ Requisitos

- Sistema operacional compatível com Ollama.
- Ollama instalado.
- Memória RAM suficiente para o modelo escolhido (o dono deste repo usa 8gb e roda o qwen2.5:3b liso com OOM killer as vezes).
- Espaço em disco para armazenar os modelos.

O desempenho depende do hardware e da quantização do modelo utilizado.


### 💻 Requisitos de Hardware

| Componente | Mínimo | Recomendado |
|---|---|---|
| Memória RAM | 8 GB | 16 GB+ |
| CPU | x86_64, 4 núcleos, 4 threads, AVX2 desejável | x86_64 moderno, 6–8 núcleos, 12–16 threads, AVX2 |
| Espaço em disco (livre) | 5 GB | 20 GB+ |
| Tipo de armazenamento | HDD | SSD |

### 🖥️ Sistemas Operacionais

| Sistema | Mínimo | Recomendado |
|---|---|---|
| Windows | Windows 10 22H2 | Windows 11 64-bit |
| Linux | Ubuntu 22.04 LTS | Ubuntu 24.04 LTS |
| macOS | macOS 13 | macOS 14+ |
---

## 🎯 Objetivos do projeto

O Torx está em desenvolvimento e possui planos de expansão.

Funcionalidades planejadas:

- [ ] Interface gráfica própria.
- [ ] Interface de chat interativa.
- [ ] Memória persistente.
- [ ] Sistema de Skills.
- [ ] Integração com ferramentas externas.
- [ ] Sistema Multi-Agent.
- [ ] Agente programador.
- [ ] Agente de pesquisa.
- [ ] Agente de revisão de código.
- [ ] Bob.Torx: um assis

---

## 🔮 Visão futura

A visão do Torx é construir uma inteligência artificial modular, capaz de trabalhar com diferentes modelos, utilizar ferramentas externas e executar tarefas cada vez mais complexas.

O objetivo é transformar o Torx em um ecossistema de IA que combine conversação, programação, automação e agentes inteligentes.

---

## 👨‍💻 Desenvolvedor

**Torx Company**

Desenvolvido por [@JustAcoder617-NewAcc](https://github.com/JustAcoder617-NewAcc).

---

## 📜 Licença

A licença do projeto ainda está sendo definida.

---

**Torx.ai — Pense. Crie. Resolve.** ☄️
