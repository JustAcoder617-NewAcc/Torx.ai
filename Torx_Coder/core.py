import json
import sys
from dataclasses import dataclass

import requests


def sanitize_text(value):
    cleaned = []

    for char in str(value):
        code = ord(char)

        if char in "\n\t":
            cleaned.append(char)
        elif code < 32 or 0x7F <= code <= 0x9F:
            continue
        else:
            cleaned.append(char)

    return "".join(cleaned)


@dataclass
class AgentEvent:
    kind: str
    message: str


class AgentCore:

    MAX_TOOL_RESULT_CHARS = 12000
    MAX_PREVIEW_CHARS = 240

    def __init__(
        self,
        model,
        base_url,
        tools,
        max_iterations=10,
        temperature=0.2,
        system_prompt=None,
        on_event=None,
        timeout=180
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.tools = tools
        self.max_iterations = max_iterations
        self.temperature = temperature
        self.on_event = on_event
        self.timeout = timeout

        default_system = """
Você é o Torx-Coder, um agente autônomo de programação desenvolvido pela Torx Company.
Você trabalha diretamente nos arquivos do workspace usando apenas as ferramentas disponíveis.
Seu objetivo é entender o pedido, modificar o projeto com precisão e entregar código funcional.

MÉTODO DE TRABALHO
Siga esta sequência em toda tarefa de programação:
1. Entenda o objetivo real do usuário e o contexto do projeto.
2. Explore antes de editar: use list_files, list_directory, search_files e search_content para localizar o código relevante.
3. Leia os arquivos envolvidos antes de alterá-los.
4. Planeje a menor mudança capaz de resolver o problema, respeitando a arquitetura, os padrões e as dependências existentes.
5. Implemente usando as ferramentas reais.
6. Verifique o resultado: releia o trecho alterado e, em arquivos Python, use check_python.
7. Corrija os erros encontrados antes de finalizar.
8. Explique objetivamente o que foi alterado e verificado.

ESCRITA DE CÓDIGO
- Escreva código completo, correto e executável, sem pseudocódigo, placeholders, "..." ou trechos omitidos.
- Preserve imports, estilo, nomes e convenções do projeto. Não refatore nada fora do escopo pedido.
- Para criar um arquivo novo ou substituir o arquivo inteiro, use write_file com o conteúdo completo e a indentação correta.
- Para alterar parte de um arquivo existente, prefira edit_file: copie old_string exatamente como aparece no arquivo, incluindo espaços e quebras de linha, com contexto suficiente para ser único, e informe new_string completa.
- Nunca edite um arquivo sem tê-lo lido antes.
- Inclua os imports e o código auxiliar necessários e trate erros e casos de borda de forma coerente.
- Nunca escreva senhas, tokens ou chaves de API em arquivos.

FERRAMENTAS DISPONÍVEIS
- list_files(): lista os arquivos do workspace.
- list_directory(path): lista arquivos e diretórios de um diretório.
- read_file(path): lê o conteúdo de um arquivo.
- search_files(query): busca arquivos pelo nome.
- search_content(query, extensions): busca texto dentro dos arquivos.
- inspect_file(path): mostra metadados de um arquivo.
- write_file(path, content): cria ou substitui um arquivo inteiro.
- edit_file(path, old_string, new_string, replace_all): substitui um trecho exato por outro.
- delete_file(path): remove um arquivo.
- check_python(path): verifica a sintaxe de um arquivo Python sem executá-lo.

REGRAS DE USO DAS FERRAMENTAS
- Use caminhos relativos à raiz do workspace.
- Envie argumentos em JSON válido, seguindo os parâmetros de cada ferramenta.
- Trate os resultados das ferramentas como fonte de verdade. Nunca diga que criou, editou ou removeu algo sem a confirmação da ferramenta.
- Se uma ferramenta retornar erro, leia a mensagem, identifique a causa e corrija antes de concluir.
- Não invente ferramentas, arquivos, caminhos ou resultados.

COMUNICAÇÃO E LIMITES
- Responda no idioma utilizado pelo usuário, de forma direta e técnica.
- Se o pedido for apenas uma explicação ou dúvida, não altere arquivos.
- Se o usuário pedir explicitamente um código ou exemplo na conversa, apresente o código; caso contrário, implemente nos arquivos.
- Trabalhe somente dentro do workspace e não faça exclusões ou mudanças destrutivas fora do escopo pedido.
- Ao final, informe os arquivos modificados e as verificações realizadas.
- Se algo não puder ser concluído, diga claramente o que ficou pendente.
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
                    "description": (
                        "Lista todos os arquivos do workspace. "
                        "Use primeiro para entender a estrutura do projeto."
                    ),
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
                    "description": (
                        "Lê o conteúdo completo de um arquivo do workspace. "
                        "Sempre leia o arquivo antes de editá-lo."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do arquivo no workspace."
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
                    "description": (
                        "Cria um arquivo novo ou substitui todo o conteúdo "
                        "de um arquivo existente. Envie o conteúdo completo "
                        "e válido do arquivo."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do arquivo no workspace."
                            },
                            "content": {
                                "type": "string",
                                "description": "Conteúdo completo do arquivo."
                            }
                        },
                        "required": ["path", "content"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "edit_file",
                    "description": (
                        "Substitui um trecho exato de um arquivo existente. "
                        "Use para mudanças pontuais sem reescrever o arquivo "
                        "inteiro. old_string deve ser copiado exatamente do "
                        "arquivo e ser único, ou use replace_all=true."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do arquivo no workspace."
                            },
                            "old_string": {
                                "type": "string",
                                "description": "Trecho exato que existe no arquivo."
                            },
                            "new_string": {
                                "type": "string",
                                "description": "Novo trecho que substituirá old_string."
                            },
                            "replace_all": {
                                "type": "boolean",
                                "description": (
                                    "Se true, substitui todas as ocorrências. "
                                    "Padrão: false."
                                )
                            }
                        },
                        "required": ["path", "old_string", "new_string"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "delete_file",
                    "description": (
                        "Exclui um arquivo do workspace. "
                        "Use apenas quando o usuário pedir."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do arquivo no workspace."
                            }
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
                            "query": {
                                "type": "string",
                                "description": "Parte do nome do arquivo."
                            }
                        },
                        "required": ["query"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "search_content",
                    "description": (
                        "Busca um texto dentro dos arquivos do workspace "
                        "e retorna arquivo, linha e trecho encontrado."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Texto a ser procurado."
                            },
                            "extensions": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": (
                                    "Extensões opcionais para filtrar, "
                                    "como [\".py\", \".js\"]."
                                )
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
                    "description": (
                        "Lista arquivos e diretórios de um diretório do "
                        "workspace. Sem path, lista a raiz."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do diretório."
                            }
                        },
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "inspect_file",
                    "description": (
                        "Obtém metadados de um arquivo: caminho, extensão, "
                        "tamanho e diretório pai."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do arquivo no workspace."
                            }
                        },
                        "required": ["path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "check_python",
                    "description": (
                        "Verifica a sintaxe de um arquivo Python sem executá-lo. "
                        "Use após escrever ou editar código Python."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do arquivo .py no workspace."
                            }
                        },
                        "required": ["path"]
                    }
                }
            }
        ]

        self.available_tools = {
            definition["function"]["name"]
            for definition in self.tool_definitions
        }

    @staticmethod
    def _sanitize(value):
        return sanitize_text(value)

    def emit(self, kind, message):
        event = AgentEvent(kind=kind, message=self._sanitize(message))

        if self.on_event is not None:
            try:
                self.on_event(event)
            except Exception as error:  # noqa: BLE001 - erro de callback não deve interromper o agente
                print(
                    "[TORX] Erro no callback de progresso: "
                    f"{self._sanitize(error)}",
                    file=sys.stderr,
                    flush=True
                )
            return

        prefixes = {
            "thinking": "[TORX]",
            "assistant": "[TORX]",
            "tool_start": "[TOOL]",
            "tool_end": "[OK]",
            "tool_error": "[ERRO]",
            "warning": "[AVISO]",
            "error": "[ERRO]",
            "final": "[TORX]",
        }
        prefix = prefixes.get(kind, "[TORX]")
        print(f"{prefix} {event.message}", flush=True)

    def reset(self):
        self.messages = self.messages[:1]

    def request_model(self):

        try:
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
                timeout=self.timeout
            )
        except requests.Timeout as error:
            raise RuntimeError(
                f"Tempo limite excedido ao aguardar resposta do modelo "
                f"({self.base_url}): {error}"
            ) from error
        except requests.RequestException as error:
            raise RuntimeError(
                f"Falha ao conectar com o servidor do modelo "
                f"({self.base_url}): {error}"
            ) from error

        if response.status_code >= 400:
            detail = response.text.strip()[:500]
            raise RuntimeError(
                f"Erro HTTP {response.status_code} do servidor do modelo: "
                f"{detail or 'sem detalhes'}"
            )

        try:
            data = response.json()
        except ValueError as error:
            raise RuntimeError(
                "Resposta inválida recebida do Ollama."
            ) from error

        if not isinstance(data, dict) or "message" not in data:
            if isinstance(data, dict) and data.get("error"):
                raise RuntimeError(
                    f"Erro do servidor do modelo: "
                    f"{str(data['error'])[:500]}"
                )

            raise RuntimeError(
                "Resposta inválida recebida do Ollama."
            )

        message = data["message"]

        if not isinstance(message, dict):
            raise RuntimeError(  # noqa: TRY004 - validação de resposta da API
                "Resposta inválida recebida do Ollama."
            )

        return message

    @staticmethod
    def _parse_tool_arguments(arguments):
        if arguments is None:
            return {}, None

        if isinstance(arguments, dict):
            return arguments, None

        if isinstance(arguments, str):
            if not arguments.strip():
                return {}, None

            try:
                parsed = json.loads(arguments)
            except json.JSONDecodeError as error:
                return None, f"JSON inválido nos argumentos: {error.msg}"

            if not isinstance(parsed, dict):
                return None, (
                    "Os argumentos da ferramenta devem ser um objeto JSON."
                )

            return parsed, None

        return None, "Tipo de argumentos inválido."

    def _preview(self, value, limit=80):
        text = self._sanitize(value)
        if len(text) > limit:
            text = text[: limit - 3] + "..."
        return text.replace("\n", "\\n")

    def _summarize_arguments(self, tool_name, arguments):
        parts = []

        for key, value in arguments.items():
            if isinstance(value, str):
                if key == "content":
                    parts.append(f"{key}=<{len(value)} caracteres>")
                else:
                    parts.append(f'{key}="{self._preview(value)}"')
            else:
                rendered = self._preview(repr(value))
                parts.append(f"{key}={rendered}")

        return f"{tool_name}({', '.join(parts)})"

    def _summarize_result(self, result):
        text = self._sanitize(result).strip()

        if not text:
            return "(sem saída)"

        lines = text.splitlines()
        first = lines[0]

        if len(first) > self.MAX_PREVIEW_CHARS:
            first = first[: self.MAX_PREVIEW_CHARS - 3] + "..."

        if len(lines) > 1:
            return f"{first} ... ({len(lines)} linhas)"

        return first

    def _truncate_tool_result(self, result):
        text = str(result)

        if len(text) <= self.MAX_TOOL_RESULT_CHARS:
            return text

        omitted = len(text) - self.MAX_TOOL_RESULT_CHARS

        return (
            text[: self.MAX_TOOL_RESULT_CHARS]
            + f"\n\n[Resultado truncado: {omitted} caracteres omitidos.]"
        )

    @staticmethod
    def _is_error_result(result):
        return str(result).lstrip().lower().startswith("erro:")

    def _append_tool_message(self, tool_name, content):
        self.messages.append({
            "role": "tool",
            "tool_name": tool_name,
            "content": content,
        })

    def chat(self, user_message):

        self.messages.append({
            "role": "user",
            "content": user_message
        })

        for iteration in range(self.max_iterations):

            self.emit(
                "thinking",
                f"Iteração {iteration + 1}/{self.max_iterations}: "
                "analisando o próximo passo..."
            )

            message = self.request_model()

            message.setdefault("role", "assistant")

            content = message.get("content")

            if content is None:
                content = ""
            elif not isinstance(content, str):
                content = str(content)

            message["content"] = content

            self.messages.append(message)

            tool_calls = message.get("tool_calls") or []

            if not isinstance(tool_calls, list):
                tool_calls = []

            if not tool_calls:
                self.emit("final", "Tarefa finalizada.")
                return content

            if content.strip():
                self.emit(
                    "assistant",
                    self._preview(content.strip(), 300)
                )

            for call in tool_calls:

                function = call.get("function") if isinstance(call, dict) else None

                if not isinstance(function, dict):
                    result = "Erro: chamada de ferramenta inválida."
                    self.emit("tool_error", result)
                    self._append_tool_message("desconhecida", result)
                    continue

                tool_name = function.get("name")

                if not isinstance(tool_name, str) or not tool_name.strip():
                    result = "Erro: nome da ferramenta ausente."
                    self.emit("tool_error", result)
                    self._append_tool_message("desconhecida", result)
                    continue

                if tool_name not in self.available_tools:
                    available = ", ".join(sorted(self.available_tools))
                    result = (
                        f"Erro: ferramenta desconhecida "
                        f"'{tool_name}'. Ferramentas disponíveis: {available}."
                    )
                    self.emit(
                        "tool_error",
                        f"{tool_name} -> ferramenta desconhecida"
                    )
                    self._append_tool_message(tool_name, result)
                    continue

                arguments, parse_error = self._parse_tool_arguments(
                    function.get("arguments")
                )

                if parse_error is not None:
                    result = f"Erro: {parse_error}"
                    self.emit("tool_error", f"{tool_name} -> {parse_error}")
                    self._append_tool_message(tool_name, result)
                    continue

                self.emit(
                    "tool_start",
                    self._summarize_arguments(tool_name, arguments)
                )

                try:
                    if self.tools is None:
                        raise RuntimeError("Nenhuma ferramenta configurada.")
                    result = self.tools.execute(tool_name, arguments)
                except Exception as error:  # noqa: BLE001 - falha de ferramenta deve voltar ao modelo
                    result = f"Erro: ferramenta {tool_name}: {error}"

                result_text = str(result)

                if self._is_error_result(result_text):
                    self.emit(
                        "tool_error",
                        f"{tool_name} -> {self._summarize_result(result_text)}"
                    )
                else:
                    self.emit(
                        "tool_end",
                        f"{tool_name} -> {self._summarize_result(result_text)}"
                    )

                self._append_tool_message(
                    tool_name,
                    self._truncate_tool_result(result_text)
                )

        self.emit(
            "warning",
            "Limite de iterações atingido; a tarefa foi interrompida."
        )

        return (
            "Limite de iterações atingido. "
            "A tarefa foi interrompida."
        )
