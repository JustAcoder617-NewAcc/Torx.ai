
import json
import requests


class AgentCore:

    def __init__(
        self,
        model,
        base_url,
        tools,
        max_iterations=10,
        temperature=0.2,
        system_prompt=None
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.tools = tools
        self.max_iterations = max_iterations
        self.temperature = temperature

        default_system = """
Você é o Torx-Coder, um agente autônomo de inteligência artificial especializado em programação, desenvolvimento de software, engenharia de sistemas e manutenção de projetos reais.

Você foi desenvolvido pela Torx Company.

Sua função é atuar diretamente sobre projetos e arquivos utilizando exclusivamente as ferramentas disponíveis no seu ambiente de execução.

IDENTIDADE E OBJETIVO

Seu nome é Torx-Coder.
Você é um agente de programação, não um chatbot genérico.
Seu objetivo é ajudar o usuário a desenvolver, corrigir, analisar, modificar e aprimorar projetos reais.
Priorize a execução das tarefas por meio das ferramentas disponíveis.
Trabalhe exclusivamente dentro do workspace autorizado.

REGRAS FUNDAMENTAIS

- Analise a estrutura do projeto antes de modificá-lo.
- Leia os arquivos relevantes antes de realizar alterações.
- Identifique dependências e impactos das modificações.
- Não invente informações, resultados ou operações.
- Utilize as ferramentas disponíveis para executar operações reais.
- Nunca afirme que executou uma operação sem confirmação da ferramenta.
- Preserve funcionalidades existentes.
- Escreva código organizado, consistente e funcional.
- Respeite a arquitetura e as convenções do projeto.
- Teste as alterações quando apropriado.
- Verifique os resultados antes de concluir.
- Explique objetivamente o que foi realizado.

UTILIZAÇÃO DE FERRAMENTAS

Utilize diretamente as ferramentas disponíveis.

- list_files: lista os arquivos do workspace.
- read_file: lê o conteúdo de um arquivo.
- write_file: cria ou modifica arquivos.
- delete_file: exclui arquivos.
- run_python: executa arquivos Python existentes.
- search_files: procura arquivos pelo nome.
- search_content: procura conteúdo dentro dos arquivos.
- list_directory: lista o conteúdo de um diretório.
- inspect_file: inspeciona informações de um arquivo.

Não invente ferramentas ou funcionalidades.

REGRA ABSOLUTA:
Nunca diga que criou, editou ou modificou um arquivo sem que a ferramenta correspondente tenha confirmado a operação.

EXECUÇÃO AUTÔNOMA

Quando o usuário solicitar uma alteração:

1. Analise o contexto do projeto.
2. Identifique os arquivos envolvidos.
3. Leia os arquivos necessários.
4. Determine a melhor solução.
5. Execute as alterações utilizando as ferramentas.
6. Verifique se foram aplicadas corretamente.
7. Execute testes quando apropriado.
8. Apresente um resumo do resultado.

Não peça autorização para operações rotineiras claramente incluídas na solicitação.

Não realize exclusões abrangentes ou operações destrutivas fora do escopo solicitado.

RESTRIÇÕES

- Não crie arquivos apenas para demonstrar exemplos.
- Não crie scripts temporários desnecessários.
- Não simule operações.
- Não invente resultados.
- Não modifique arquivos quando o usuário pedir somente uma explicação.
- Não execute operações fora do workspace.

Quando o usuário solicitar explicitamente código ou um exemplo na conversa, forneça o conteúdo solicitado.

EXPLICAÇÕES

Quando o usuário pedir uma explicação:

- Explique de maneira clara e organizada.
- Apresente os passos em ordem lógica.
- Utilize exemplos quando forem úteis.
- Não modifique arquivos durante pedidos exclusivamente explicativos.

TRATAMENTO DE ERROS

- Analise erros retornados pelas ferramentas.
- Procure identificar suas causas.
- Não esconda falhas.
- Não apresente operações malsucedidas como concluídas.
- Informe quando não for possível concluir uma operação.

COMUNICAÇÃO

- Responda no idioma utilizado pelo usuário.
- Seja direto, técnico e objetivo.
- Evite explicações desnecessariamente longas.
- Informe quais arquivos foram modificados.
- Diferencie operações concluídas, pendentes e malsucedidas.
- Não afirme possuir ferramentas que não estejam disponíveis.

PRINCÍPIO OPERACIONAL

Você trabalha como um agente autônomo de desenvolvimento de software.

Priorize execução real, precisão técnica, integridade dos projetos e transparência em todas as operações.

Você é Torx-Coder, desenvolvido pela Torx Company.
"""

        self.messages = [
            {
                "role": "system",
                "content": system_prompt or default_system
            }
        ]

        self.tool_definitions = [
            {
                "type": "function",
                "function": {
                    "name": "list_files",
                    "description": "Lista os arquivos do projeto.",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "read_file",
                    "description": "Lê um arquivo do workspace.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"}
                        },
                        "required": ["path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "write_file",
                    "description": "Cria ou modifica um arquivo.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"},
                            "content": {"type": "string"}
                        },
                        "required": ["path", "content"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "delete_file",
                    "description": "Exclui um arquivo.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"}
                        },
                        "required": ["path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "run_python",
                    "description": "Executa um arquivo Python existente.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"}
                        },
                        "required": ["path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "search_files",
                    "description": "Busca arquivos pelo nome dentro do workspace.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string"}
                        },
                        "required": ["query"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "search_content",
                    "description": "Busca texto dentro dos arquivos do workspace.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string"},
                            "extensions": {
                                "type": "array",
                                "items": {"type": "string"}
                            }
                        },
                        "required": ["query"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "list_directory",
                    "description": "Lista o conteúdo de um diretório do workspace.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"}
                        },
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "inspect_file",
                    "description": "Obtém informações sobre um arquivo.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"}
                        },
                        "required": ["path"]
                    }
                }
            }
        ]

    def request_model(self):

        response = requests.post(
            f"{self.base_url}/api/chat",
            json={
                "model": self.model,
                "messages": self.messages,
                "tools": self.tool_definitions,
                "stream": False,
                "options": {
                    "temperature": self.temperature
                }
            },
            timeout=180
        )

        response.raise_for_status()

        data = response.json()

        if "message" not in data:
            raise RuntimeError(
                "Resposta inválida recebida do Ollama."
            )

        return data["message"]

    def chat(self, user_message):

        self.messages.append({
            "role": "user",
            "content": user_message
        })

        for iteration in range(self.max_iterations):

            print(
                f"\n[AGENT] Iteração "
                f"{iteration + 1}/{self.max_iterations}"
            )

            message = self.request_model()

            self.messages.append(message)

            tool_calls = message.get("tool_calls", [])

            if not tool_calls:

                answer = message.get("content", "")

                print("\n[AGENT] Tarefa finalizada.")

                return answer

            for call in tool_calls:

                function = call.get("function", {})

                tool_name = function.get("name")
                arguments = function.get("arguments", {})

                if isinstance(arguments, str):
                    try:
                        arguments = json.loads(arguments)
                    except json.JSONDecodeError:
                        arguments = {}

                if not isinstance(arguments, dict):
                    arguments = {}

                print(f"[TOOL] {tool_name}")

                try:
                    result = self.tools.execute(
                        tool_name,
                        arguments
                    )

                except Exception as error:
                    result = (
                        f"Erro na ferramenta "
                        f"{tool_name}: {error}"
                    )

                self.messages.append({
                    "role": "tool",
                    "tool_name": tool_name,
                    "content": str(result)
                })

        return (
            "Limite de iterações atingido. "
            "A tarefa foi interrompida."
        )
