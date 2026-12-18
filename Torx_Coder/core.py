
import requests
import json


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
Você é um agente autônomo de programação.

Seu trabalho é modificar projetos reais utilizando
as ferramentas disponíveis.

REGRAS:

1. Sempre analise o projeto antes de modificá-lo.
2. Leia arquivos antes de editá-los.
3. Não invente resultados de ferramentas.
4. Crie código organizado e funcional.
5. Teste suas alterações quando apropriado.
6. Explique o que foi realizado.
7. Nunca diga que modificou um arquivo sem usar write_file.

Você trabalha exclusivamente dentro do workspace.
Você não precisa criar códigos em linguagem nenhuma para escrever ler ou fazer algo, apenas chame as tools disponiveis.
Escreva código em um arquivo apenas se o usuário pedir.
Caso o usuário peça, explique passo a passo de algo para ele.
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
                    "description": "Lê um arquivo.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string"
                            }
                        },
                        "required": ["path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "write_file",
                    "description": "Cria ou sobrescreve um arquivo.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string"
                            },
                            "content": {
                                "type": "string"
                            }
                        },
                        "required": [
                            "path",
                            "content"
                        ]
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
                            "path": {
                                "type": "string"
                            }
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
                            "path": {
                                "type": "string"
                            }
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

        return response.json()["message"]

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

                function = call["function"]

                tool_name = function["name"]
                arguments = function.get("arguments", {})

                if isinstance(arguments, str):
                    arguments = json.loads(arguments)

                print(f"[TOOL] {tool_name}")

                try:
                    result = self.tools.execute(
                        tool_name,
                        arguments
                    )

                except Exception as error:
                    result = f"Erro na ferramenta: {error}"

                self.messages.append({
                    "role": "tool",
                    "tool_name": tool_name,
                    "content": str(result)
                })

        return (
            "Limite de iterações atingido. "
            "A tarefa foi interrompida."
        )
