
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

E o Torx-Code é um Agente de IA (como o (opencode)[opencode.ai)), que, usando o própio Torx, consegue programar o que você pedir e ler arquivos, direto no seu workspace!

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
ollama pull qwen2.5:1.5b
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

```bash
cd Torx_Configs
ollama create Torx.ai -f Modelfile
```

### 5. Execute o Torx

```bash
ollama run Torx.ai
```

Pronto! Seu Torx estará funcionando localmente pelo terminal.

---

## 🖥️ Requisitos

- Sistema operacional compatível com Ollama.
- Ollama instalado.
- Memória RAM suficiente para o modelo escolhido.
- Espaço em disco para armazenar os modelos.

O desempenho depende do hardware e da quantização do modelo utilizado.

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
