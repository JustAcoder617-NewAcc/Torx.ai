# AVISO: É PRA DEIXAR O CÓDIGO PEGANDO VARS DO .ENV, NADA DEFINIDO DIRETO VIA VARIAVEIS.

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import requests

# O .env da aplicação fica na raiz do repositório. O .env do workspace é um
# arquivo do projeto editado (e protegido das ferramentas): carregá-lo aqui
# deixaria o projeto sob edição sobrescrever AGENT_MODEL e injetar variáveis
# arbitrárias no processo do agente, como HTTP_PROXY.
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


class ConfigError(RuntimeError):
    """Configuração ausente ou ilegível: a aplicação não pode iniciar."""


# Nome de cada campo da configuração no .env. É a única fonte de valores do
# agente: nenhum campo tem padrão no código.
ENV_VAR_NAMES = {
    "provider": "LLM_PROVIDER",
    "model": "AGENT_MODEL",
    "name": "AGENT_NAME",
    "base_url": "OLLAMA_BASE_URL",
    "temperature": "TEMPERATURE",
    "num_ctx": "OLLAMA_NUM_CTX",
    "num_predict": "OLLAMA_NUM_PREDICT",
    "max_iterations": "MAX_ITERATIONS",
}

REQUIRED_ENV_VARS = tuple(ENV_VAR_NAMES.values())


_ENV_ESCAPES = {
    "\\": "\\",
    "'": "'",
    '"': '"',
    "n": "\n",
    "r": "\r",
    "t": "\t",
}

# Em aspas simples o python-dotenv só decodifica \\ e \'; as demais sequências
# continuam literais.
_ENV_SINGLE_QUOTE_ESCAPES = {
    "\\": "\\",
    "'": "'",
}


def _split_quoted_value(value):
    """Separa o conteúdo de um valor entre aspas do que vem depois delas.

    Devolve `(conteúdo, resto)` ou `None` quando as aspas não fecham.
    """

    quote = value[0]
    index = 1

    while index < len(value):
        char = value[index]

        if char == "\\":
            index += 2
            continue

        if char == quote:
            return value[1:index], value[index + 1:]

        index += 1

    return None


def _unescape_quoted_value(value, quote):
    escapes = _ENV_ESCAPES if quote == '"' else _ENV_SINGLE_QUOTE_ESCAPES
    result = []
    index = 0

    while index < len(value):
        char = value[index]

        if char == "\\" and index + 1 < len(value):
            replacement = escapes.get(value[index + 1])

            if replacement is not None:
                result.append(replacement)
                index += 2
                continue

        result.append(char)
        index += 1

    return "".join(result)


def _parse_env_line(raw_line):
    line = raw_line.strip()

    if not line or line.startswith("#") or "=" not in line:
        return None

    key, value = line.split("=", 1)
    key = key.strip()

    # O python-dotenv, que carrega o mesmo arquivo nas aplicações, aceita o
    # prefixo "export" herdado dos arquivos escritos para o shell.
    if key.startswith("export "):
        key = key[len("export "):].strip()

    # "#" só abre comentário quando há um espaço antes dele; logo, um "#" que
    # já é o primeiro caractere depois do "=" é literal (`K=#x`) ou abre um
    # comentário que esvazia o valor (`K= #x`).
    starts_with_comment = value[:1].isspace() and value.lstrip().startswith("#")

    value = value.strip()

    if starts_with_comment:
        return key, ""

    if value[:1] in ("'", '"'):
        quoted = _split_quoted_value(value)

        if quoted is None:
            return None

        inner, remainder = quoted
        remainder = remainder.strip()

        # Depois das aspas só pode vir o fim da linha ou um comentário; o
        # python-dotenv descarta a linha quando há qualquer outro texto.
        if remainder and not remainder.startswith("#"):
            return None

        return key, _unescape_quoted_value(inner, value[0])

    # Comentário inline: só vale precedido de espaço, como no python-dotenv.
    for marker in (" #", "\t#"):
        index = value.find(marker)
        if index != -1:
            value = value[:index].rstrip()

    return key, value


def _read_env_file(dotenv_path=None):
    """Lê o .env e devolve as variáveis encontradas, sem tocar em `os.environ`.

    O .env é a única fonte de configuração do Torx-Code: um arquivo ausente ou
    ilegível é erro de configuração, nunca motivo para seguir com valores
    padrão do código.
    """

    path = ENV_PATH if dotenv_path is None else Path(dotenv_path)

    try:
        # utf-8-sig: editores do Windows gravam .env com BOM e, sem removê-lo,
        # a primeira chave viraria "\ufeffLLM_PROVIDER" e seria ignorada.
        with open(path, encoding="utf-8-sig") as env_file:
            raw_lines = env_file.readlines()
    except FileNotFoundError as error:
        raise ConfigError(
            f"Arquivo .env não encontrado em {path}. "
            "Copie .env.example para .env e preencha as variáveis."
        ) from error
    except (OSError, UnicodeDecodeError) as error:
        raise ConfigError(f"Não foi possível ler {path}: {error}") from error

    values = {}

    for raw_line in raw_lines:
        assignment = _parse_env_line(raw_line)

        if assignment is None:
            continue

        key, value = assignment

        if key:
            values[key] = value

    return values


def _env_int(values, name):
    try:
        return int(values[name].strip())
    except ValueError as error:
        raise ValueError(
            f"{name} deve ser um número inteiro válido."
        ) from error


def _env_float(values, name):
    try:
        return float(values[name].strip())
    except ValueError as error:
        raise ValueError(
            f"{name} deve ser um número válido."
        ) from error


@dataclass
class AgentConfig:
    """Configuração do agente, sempre lida do .env.

    Nenhum campo tem valor padrão: quem instancia esta classe precisa fornecer
    todos os valores, e `load_config()` é a única forma de obtê-los em
    produção.
    """

    provider: str
    model: str
    name: str
    base_url: str
    temperature: float
    num_ctx: int
    num_predict: int
    max_iterations: int

    def __post_init__(self):
        self.base_url = self.base_url.rstrip("/")

        if self.provider != "ollama":
            raise RuntimeError(f"Provedor não suportado: {self.provider}")

        for field in ("model", "name", "base_url"):
            value = getattr(self, field)

            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"{ENV_VAR_NAMES[field]} não pode ficar vazio."
                )

        self._check_temperature()
        self._check_int("num_ctx", minimum=1)
        # O Ollama usa -1 em num_predict para "sem limite de tokens gerados".
        self._check_int("num_predict", minimum=-1)
        self._check_int("max_iterations", minimum=1)

    def _check_temperature(self):
        name = ENV_VAR_NAMES["temperature"]
        value = self.temperature

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} deve ser um número válido.")

        if not 0 <= value <= 2:
            raise ValueError(f"{name} deve estar entre 0 e 2.")

    def _check_int(self, field, minimum):
        name = ENV_VAR_NAMES[field]
        value = getattr(self, field)

        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} deve ser um número inteiro válido.")

        if value < minimum:
            raise ValueError(f"{name} deve ser maior ou igual a {minimum}.")


def load_config(dotenv_path=None):
    """Monta o `AgentConfig` a partir do .env.

    Erro de configuração quando o arquivo não existe ou quando alguma variável
    obrigatória está ausente, vazia ou inválida.
    """

    values = _read_env_file(dotenv_path)

    missing = [
        name for name in REQUIRED_ENV_VARS if not values.get(name, "").strip()
    ]

    if missing:
        raise ConfigError(
            "Variável(is) ausente(s) no .env: " + ", ".join(missing) + "."
        )

    return AgentConfig(
        provider=values["LLM_PROVIDER"].strip().lower(),
        model=values["AGENT_MODEL"].strip(),
        name=values["AGENT_NAME"].strip(),
        base_url=values["OLLAMA_BASE_URL"].strip(),
        temperature=_env_float(values, "TEMPERATURE"),
        num_ctx=_env_int(values, "OLLAMA_NUM_CTX"),
        num_predict=_env_int(values, "OLLAMA_NUM_PREDICT"),
        max_iterations=_env_int(values, "MAX_ITERATIONS"),
    )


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


class _TransientModelError(RuntimeError):
    """Falha temporária ao falar com o servidor do modelo.

    Só esse tipo de erro é repetido: ele cobre servidor reiniciando, modelo
    ainda carregando na memória e limites de requisição momentâneos.
    """


class AgentCore:

    MAX_TOOL_RESULT_CHARS = 12000
    MAX_PREVIEW_CHARS = 240
    # Estimativa conservadora de caracteres por token usada para derivar o
    # orçamento de histórico a partir do OLLAMA_NUM_CTX do .env.
    CHARS_PER_TOKEN = 3
    CONTEXT_BUDGET_RATIO = 0.75
    KEEP_RECENT_TOOL_RESULTS = 3
    MAX_RETRIES = 2
    RETRY_BACKOFF_SECONDS = 1.0
    RETRYABLE_STATUS_CODES = frozenset({408, 429, 500, 502, 503, 504})
    MAX_IDENTICAL_TOOL_CALLS = 3
    MAX_LOOP_CORRECTIONS = 2
    COMPACTED_TOOL_RESULT_PREFIX = "[Resultado omitido"
    COMPACTED_TOOL_RESULT_TEMPLATE = (
        COMPACTED_TOOL_RESULT_PREFIX
        + " para economizar contexto: {size} caracteres. "
        "Repita a ferramenta ou releia o arquivo se precisar do conteúdo.]"
    )

    # Prefixos que marcam um resultado de ferramenta como falha. As ferramentas
    # respondem em inglês e o Workspace em português; os dois idiomas precisam
    # ser reconhecidos para o evento `tool_error` continuar correto.
    _ERROR_RESULT_PREFIXES = ("erro:", "error:")

    # Promessas de ação que o modelo costuma escrever em vez de chamar a
    # ferramenta correspondente. O modelo responde no idioma do usuário, então
    # os gatilhos cobrem português e inglês.
    _ACTION_PROMISE_HINTS = (
        "vou criar",
        "vou escrever",
        "vou editar",
        "vou atualizar",
        "vou modificar",
        "vou salvar",
        "vou excluir",
        "vou remover",
        "vou ler",
        "vou verificar",
        "i will create",
        "i will write",
        "i will edit",
        "i will update",
        "i will modify",
        "i will save",
        "i will delete",
        "i will remove",
        "i will read",
        "i will check",
        "i'll create",
        "i'll write",
        "i'll edit",
        "i'll update",
        "let me create",
        "let me write",
        "let me edit",
        "let me update",
        "let me read",
        "let me check",
    )

    _NUDGE_INSTRUCTION = (
        "Execute a ferramenta apropriada agora em vez de "
        "apenas descrever o que vai fazer."
    )

    def __init__(
        self,
        tools,
        config,
        on_event=None,
        timeout=180,
        max_context_chars=None,
        max_retries=None,
        retry_backoff=None
    ):
        self.config = config
        self.model = config.model
        self.base_url = config.base_url.rstrip("/")
        self.tools = tools
        self.max_iterations = config.max_iterations
        self.temperature = config.temperature
        self.on_event = on_event
        self.timeout = timeout
        self.num_ctx = config.num_ctx
        self.num_predict = config.num_predict
        self.max_context_chars = self._resolve_context_budget(
            max_context_chars, self.num_ctx
        )
        self.max_retries = self._resolve_max_retries(max_retries)
        self.retry_backoff = self._resolve_retry_backoff(retry_backoff)
        self.compacted_tool_results = 0
        self.dropped_turns = 0
        self.model_request_retries = 0
        self._terminal_stream_open = False
        # O system prompt é o do próprio modelo (Modelfile); o agente não
        # injeta um prompt próprio nem lê um do .env.
        self.messages = []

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
                    "name": "web_search",
                    "description": (
                        "Pesquisa informações na internet usando "
                        "um mecanismo de busca. Utilize quando precisar "
                        "de informações externas, notícias, documentação, "
                        "referências ou informações atualizadas."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Termo ou pergunta para pesquisar na internet."
                            },
                            "max_results": {
                                "type": "integer",
                                "description": (
                                    "Quantidade máxima de resultados "
                                    "a retornar, entre 1 e 10."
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
            },
            {
                "type": "function",
                "function": {
                    "name": "create_directory",
                    "description": (
                        "Cria um diretório no workspace. "
                        "Cria também os diretórios pais necessários."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do diretório."
                            }
                        },
                        "required": ["path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "rename_file",
                    "description": (
                        "Renomeia um arquivo existente dentro do workspace. "
                        "Não sobrescreve arquivos existentes."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho atual do arquivo."
                            },
                            "new_path": {
                                "type": "string",
                                "description": "Novo caminho do arquivo."
                            }
                        },
                        "required": ["path", "new_path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "copy_file",
                    "description": (
                        "Copia um arquivo existente para outro caminho "
                        "dentro do workspace. Não sobrescreve destinos."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho do arquivo original."
                            },
                            "destination": {
                                "type": "string",
                                "description": "Caminho de destino da cópia."
                            }
                        },
                        "required": ["path", "destination"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "move_file",
                    "description": (
                        "Move um arquivo para outro diretório do workspace. "
                        "Não sobrescreve arquivos existentes."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho atual do arquivo."
                            },
                            "destination": {
                                "type": "string",
                                "description": "Novo caminho do arquivo."
                            }
                        },
                        "required": ["path", "destination"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "read_lines",
                    "description": (
                        "Lê um intervalo específico de linhas de um arquivo. "
                        "Use para consultar partes de arquivos grandes."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do arquivo."
                            },
                            "start": {
                                "type": "integer",
                                "description": "Linha inicial, começando em 1."
                            },
                            "end": {
                                "type": "integer",
                                "description": "Linha final inclusiva."
                            }
                        },
                        "required": ["path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "tree_directory",
                    "description": (
                        "Mostra a estrutura hierárquica de diretórios e "
                        "arquivos do workspace. Útil para entender a "
                        "organização de um projeto."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Diretório inicial. Padrão: raiz."
                            },
                            "max_depth": {
                                "type": "integer",
                                "description": "Profundidade máxima entre 1 e 20."
                            }
                        },
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_file_info",
                    "description": (
                        "Obtém informações e metadados de um arquivo, "
                        "incluindo tamanho, extensão e datas."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do arquivo."
                            }
                        },
                        "required": ["path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_file_hash",
                    "description": (
                        "Calcula o hash SHA-256 de um arquivo. "
                        "Útil para verificar integridade e alterações."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do arquivo."
                            }
                        },
                        "required": ["path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "compare_files",
                    "description": (
                        "Compara dois arquivos de texto e retorna um diff "
                        "unificado mostrando as diferenças entre eles."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path1": {
                                "type": "string",
                                "description": "Caminho do primeiro arquivo."
                            },
                            "path2": {
                                "type": "string",
                                "description": "Caminho do segundo arquivo."
                            }
                        },
                        "required": ["path1", "path2"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "count_lines",
                    "description": (
                        "Conta o total de linhas, linhas vazias e linhas "
                        "não vazias de um arquivo."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Caminho relativo do arquivo."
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

    @classmethod
    def _looks_like_unexecuted_action(cls, text):
        lowered = str(text).lower()
        return any(hint in lowered for hint in cls._ACTION_PROMISE_HINTS)

    @classmethod
    def _default_context_budget(cls, num_ctx):
        return int(num_ctx * cls.CHARS_PER_TOKEN * cls.CONTEXT_BUDGET_RATIO)

    @classmethod
    def _resolve_context_budget(cls, max_context_chars, num_ctx):
        if max_context_chars is None:
            return cls._default_context_budget(num_ctx)

        if isinstance(max_context_chars, bool) or not isinstance(
            max_context_chars, int
        ):
            raise TypeError("O limite de contexto precisa ser um inteiro.")

        if max_context_chars <= 0:
            raise ValueError("O limite de contexto precisa ser positivo.")

        return max_context_chars

    @classmethod
    def _resolve_max_retries(cls, max_retries):
        if max_retries is None:
            return cls.MAX_RETRIES

        if isinstance(max_retries, bool) or not isinstance(max_retries, int):
            raise TypeError("O número de tentativas precisa ser um inteiro.")

        if max_retries < 0:
            raise ValueError(
                "O número de tentativas não pode ser negativo."
            )

        return max_retries

    @classmethod
    def _resolve_retry_backoff(cls, retry_backoff):
        if retry_backoff is None:
            return cls.RETRY_BACKOFF_SECONDS

        if isinstance(retry_backoff, bool) or not isinstance(
            retry_backoff, (int, float)
        ):
            raise TypeError("O intervalo entre tentativas precisa ser numérico.")

        if retry_backoff < 0:
            raise ValueError(
                "O intervalo entre tentativas não pode ser negativo."
            )

        return float(retry_backoff)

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

        # Os eventos "*_delta" são incrementais: cada um traz apenas o próximo
        # pedaço da resposta. Tratá-los como linha de progresso imprimiria um
        # "[TORX] ..." por fragmento e quebraria a resposta em várias linhas.
        if kind == "thinking_delta":
            # O raciocínio do modelo é uma visão da UI; no terminal ele só
            # se misturaria à resposta.
            return

        if kind == "assistant_delta":
            if self._terminal_stream_open:
                print(event.message, end="", flush=True)
                return

            self._terminal_stream_open = True
            print(f"[TORX] {event.message}", end="", flush=True)
            return

        # Qualquer outro evento é uma linha própria: a resposta em streaming
        # precisa ser encerrada antes para não colar no prefixo seguinte.
        if self._terminal_stream_open:
            print(flush=True)
            self._terminal_stream_open = False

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
        self.messages = []

    def request_model(self):
        """Pede a próxima mensagem ao modelo, repetindo falhas temporárias.

        Um servidor local reiniciando, o modelo ainda carregando na memória ou
        um 429 momentâneo não podem derrubar a tarefa inteira depois de várias
        chamadas de ferramenta bem-sucedidas.
        """

        attempts = self.max_retries + 1

        for attempt in range(1, attempts + 1):
            try:
                return self._request_model_once()
            except _TransientModelError as error:
                if attempt >= attempts:
                    raise

                delay = self.retry_backoff * (2 ** (attempt - 1))
                self.model_request_retries += 1

                self.emit(
                    "warning",
                    f"Falha temporária ao contatar o modelo "
                    f"(tentativa {attempt}/{attempts}): {error} "
                    f"Nova tentativa em {delay:.1f}s."
                )

                if delay > 0:
                    time.sleep(delay)

        raise RuntimeError(  # pragma: no cover - inalcançável
            "Nenhuma tentativa de requisição foi executada."
        )

    def _request_model_once(self):
        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": self.messages,
                    "tools": self.tool_definitions,
                    "stream": True,
                    "options": {
                        "temperature": self.temperature,
                        "num_ctx": self.num_ctx,
                        "num_predict": self.num_predict,
                    }
                },
                timeout=self.timeout,
                stream=True
            )

        except requests.Timeout as error:
            raise _TransientModelError(
                f"Tempo limite excedido ao aguardar resposta do modelo "
                f"({self.base_url}): {error}"
            ) from error

        except requests.RequestException as error:
            raise _TransientModelError(
                f"Falha ao conectar com o servidor do modelo "
                f"({self.base_url}): {error}"
            ) from error

        # A resposta é aberta em modo streaming: o close() garante a devolução
        # da conexão ao pool mesmo quando a leitura do corpo de erro falha.
        if response.status_code >= 400:
            try:
                detail = response.text.strip()[:500]
            except requests.RequestException:
                detail = ""

            response.close()

            if response.status_code in self.RETRYABLE_STATUS_CODES:
                raise _TransientModelError(
                    f"Erro HTTP {response.status_code} do servidor do modelo: "
                    f"{detail or 'sem detalhes'}"
                )

            raise RuntimeError(
                f"Erro HTTP {response.status_code} do servidor do modelo: "
                f"{detail or 'sem detalhes'}"
            )

        content_parts = []
        tool_calls = []
        thinking_parts = []
        done = False
        done_reason = None
        received_message = False

        try:
            for line in response.iter_lines():
                if not line:
                    continue

                try:
                    data = json.loads(line)
                except json.JSONDecodeError as error:
                    # O Ollama sempre fecha o stream com um objeto "done".
                    # Uma linha ilegível significa corpo truncado ou página de
                    # erro de um proxy: aceitar o texto parcial faria a tarefa
                    # terminar com uma resposta incompleta.
                    raise _TransientModelError(
                        "Resposta inválida recebida do Ollama: "
                        "stream interrompido."
                    ) from error

                if not isinstance(data, dict):
                    raise _TransientModelError(
                        "Resposta inválida recebida do Ollama."
                    )

                if data.get("error"):
                    raise RuntimeError(
                        f"Erro do servidor do modelo: "
                        f"{str(data['error'])[:500]}"
                    )

                if "done" in data:
                    done = bool(data.get("done"))

                if data.get("done_reason") is not None:
                    done_reason = data.get("done_reason")

                message = data.get("message")

                if message is None:
                    # Só o objeto final de alguns servidores vem sem "message".
                    continue

                if not isinstance(message, dict):
                    raise _TransientModelError(
                        "Resposta inválida recebida do Ollama."
                    )

                received_message = True

                # STREAMING DO THINKING REAL DO MODELO
                thinking = (
                    message.get("thinking")
                    or message.get("reasoning")
                    or message.get("reasoning_content")
                    or ""
                )

                if isinstance(thinking, str) and thinking:
                    thinking_parts.append(thinking)
                    self.emit("thinking_delta", thinking)

                # Resposta pública do modelo em tempo real.
                content = message.get("content")

                if content is not None and not isinstance(content, str):
                    # Alguns servidores devolvem números ou listas no campo
                    # content; descartá-los perderia a resposta inteira.
                    content = str(content)

                if content:
                    content_parts.append(content)
                    self.emit("assistant_delta", content)

                # Preserva chamadas de ferramentas. O stream pode entregar as
                # chamadas em pedaços: sobrescrever a lista descartaria as
                # chamadas recebidas nos pedaços anteriores.
                incoming_tools = message.get("tool_calls")

                if isinstance(incoming_tools, list) and incoming_tools:
                    tool_calls.extend(incoming_tools)

        except requests.RequestException as error:
            raise _TransientModelError(
                f"Conexão interrompida durante o streaming: {error}"
            ) from error

        finally:
            response.close()

        if not received_message and not done:
            raise RuntimeError(
                "Resposta inválida recebida do Ollama."
            )

        return {
            "role": "assistant",
            "content": "".join(content_parts),
            "thinking": "".join(thinking_parts),
            "tool_calls": tool_calls,
            "done": done,
            "done_reason": done_reason,
        }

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

    @staticmethod
    def _call_signature(tool_name, arguments):
        try:
            rendered = json.dumps(
                arguments,
                sort_keys=True,
                ensure_ascii=False,
                default=str
            )
        except (TypeError, ValueError):
            rendered = repr(arguments)

        return f"{tool_name}:{rendered}"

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
        # O limite por resultado nunca pode passar do orçamento inteiro do
        # histórico: um único read_file maior que o orçamento não poderia ser
        # compactado depois (o turno atual nunca é descartado) e o prompt
        # enviado ao Ollama estouraria a janela do modelo.
        limit = min(self.MAX_TOOL_RESULT_CHARS, self.max_context_chars)

        if len(text) <= limit:
            return text

        omitted = len(text) - limit

        return (
            text[:limit]
            + f"\n\n[Resultado truncado: {omitted} caracteres omitidos.]"
        )

    @staticmethod
    def _is_error_result(result):
        # As ferramentas respondem em inglês e o workspace em português: sem os
        # dois prefixos, toda falha de ferramenta era anunciada como sucesso.
        return str(result).lstrip().lower().startswith(AgentCore._ERROR_RESULT_PREFIXES)

    @staticmethod
    def _message_role(message):
        return message.get("role") if isinstance(message, dict) else None

    @staticmethod
    def _message_size(message):
        content = message.get("content") if isinstance(message, dict) else None
        size = len(content) if isinstance(content, str) else 0

        tool_calls = message.get("tool_calls") if isinstance(message, dict) else None

        if isinstance(tool_calls, list):
            size += len(json.dumps(tool_calls, ensure_ascii=False, default=str))

        return size

    def history_size(self):
        return sum(self._message_size(message) for message in self.messages)

    def _compact_old_tool_results(self):
        """Troca o conteúdo de resultados antigos por um marcador curto.

        As últimas `KEEP_RECENT_TOOL_RESULTS` saídas são preservadas porque são
        as que o modelo está usando no passo atual.
        """

        indexes = [
            index
            for index, message in enumerate(self.messages)
            if self._message_role(message) == "tool"
        ]

        total = self.history_size()
        compacted = 0

        for index in indexes[: -self.KEEP_RECENT_TOOL_RESULTS]:
            if total <= self.max_context_chars:
                break

            message = self.messages[index]
            content = message.get("content")

            if not isinstance(content, str):
                continue

            if content.startswith(self.COMPACTED_TOOL_RESULT_PREFIX):
                continue

            placeholder = self.COMPACTED_TOOL_RESULT_TEMPLATE.format(
                size=len(content)
            )

            if len(placeholder) >= len(content):
                continue

            message["content"] = placeholder
            total -= len(content) - len(placeholder)
            compacted += 1

        self.compacted_tool_results += compacted

        return compacted

    def _turn_spans(self):
        spans = []
        index = 0

        while index < len(self.messages):
            if self._message_role(self.messages[index]) != "user":
                index += 1
                continue

            start = index
            index += 1

            while (
                index < len(self.messages)
                and self._message_role(self.messages[index]) != "user"
            ):
                index += 1

            spans.append((start, index))

        return spans

    def _drop_oldest_turn(self):
        spans = self._turn_spans()

        # O último turno é a tarefa em andamento e nunca pode ser descartado.
        if len(spans) < 2:
            return False

        start, end = spans[0]
        del self.messages[start:end]
        self.dropped_turns += 1

        return True

    def apply_context_budget(self):
        """Reduz o histórico quando ele passa de `max_context_chars`.

        Primeiro compacta resultados antigos de ferramentas (mantendo a
        estrutura da conversa) e só depois descarta turnos antigos inteiros,
        nunca o turno atual. A mensagem de sistema é sempre preservada.
        """

        if len(self.messages) <= 1 or self.history_size() <= self.max_context_chars:
            return 0

        compacted = self._compact_old_tool_results()
        dropped = 0

        while (
            self.history_size() > self.max_context_chars
            and self._drop_oldest_turn()
        ):
            dropped += 1

        actions = []

        if compacted:
            actions.append(
                f"{compacted} resultado(s) de ferramenta compactado(s)"
            )

        if dropped:
            actions.append(f"{dropped} turno(s) antigo(s) descartado(s)")

        if actions:
            self.emit(
                "warning",
                "Histórico acima de "
                f"{self.max_context_chars} caracteres; "
                + " e ".join(actions)
                + "."
            )

        return compacted + dropped

    def _discard_message(self, message):
        for index, current in enumerate(self.messages):
            if current is message:
                del self.messages[index]
                return True

        return False

    def _append_tool_message(self, tool_name, content):
        self.messages.append({
            "role": "tool",
            "tool_name": tool_name,
            "content": content,
        })

    def chat(self, user_message):
        """Executa uma tarefa e mantém o histórico consistente.

        Quando a tarefa falha (modelo fora do ar, HTTP definitivo), o turno é
        removido do histórico: deixar o pedido sem resposta faria o modelo
        seguinte responder aos dois pedidos e gastaria o orçamento de contexto
        com um turno morto.
        """

        user_record = {
            "role": "user",
            "content": user_message
        }

        self.messages.append(user_record)

        try:
            return self._run_task()
        except Exception:
            self._rollback_turn(user_record)
            raise

    def _rollback_turn(self, user_record):
        """Descarta do histórico o turno que falhou, a partir do pedido.

        A remoção é por identidade porque o corte de contexto desloca os
        índices das mensagens.
        """

        for index, message in enumerate(self.messages):
            if message is user_record:
                del self.messages[index:]

                self.emit(
                    "warning",
                    "Turno descartado do histórico: a tarefa falhou "
                    "antes de terminar."
                )

                return True

        return False

    def _run_task(self):
        """Loop de iterações da tarefa em andamento até uma resposta final."""

        nudge_count = 0
        nudge_message = None
        last_call_signature = None
        identical_calls = 0
        loop_corrections = 0

        for iteration in range(self.max_iterations):

            self.emit(
                "thinking",
                f"Iteração {iteration + 1}/{self.max_iterations}: "
                "aguardando o modelo..."
            )

            self.apply_context_budget()

            try:
                raw_message = self.request_model()
            finally:
                # A instrução temporária já foi enviada na requisição acima.
                # Mantê-la no histórico pediria execução de ferramenta de novo
                # em turnos futuros e sem relação, então ela sai do histórico
                # mesmo quando a requisição falha. O descarte é feito por
                # identidade porque o orçamento de contexto pode deslocar os
                # índices das mensagens.
                if nudge_message is not None:
                    self._discard_message(nudge_message)
                    nudge_message = None

            done_reason = raw_message.get("done_reason")

            content = raw_message.get("content")
            if content is None:
                content = ""
            elif not isinstance(content, str):
                content = str(content)

            tool_calls = raw_message.get("tool_calls") or []
            if not isinstance(tool_calls, list):
                tool_calls = []

            # Mantém apenas campos esperados do protocolo de chat no histórico.
            history_message = {
                "role": "assistant",
                "content": content,
            }
            if tool_calls:
                history_message["tool_calls"] = tool_calls

            self.messages.append(history_message)

            if done_reason == "length":
                self.emit(
                    "warning",
                    "O modelo atingiu o limite de tokens/contexto "
                    f"(done_reason='length', num_ctx={self.num_ctx})."
                )

            # O modelo encerrou sem chamar ferramentas.
            if not tool_calls:
                if done_reason == "length":
                    truncated = (
                        "Resposta truncada pelo limite de tokens "
                        f"(num_ctx={self.num_ctx}). Aumente OLLAMA_NUM_CTX ou "
                        "OLLAMA_NUM_PREDICT no .env, ou reduza o contexto "
                        "enviado."
                    )
                    self.emit("warning", truncated)
                    self.emit("final", f"Tarefa finalizada ({done_reason}).")
                    return content.strip() or truncated

                if (
                    nudge_count < 1
                    and iteration + 1 < self.max_iterations
                    and self._looks_like_unexecuted_action(content)
                ):
                    nudge_count += 1
                    self.emit(
                        "warning",
                        "Modelo mencionou ação sem chamar ferramenta; "
                        "solicitando execução direta..."
                    )
                    nudge_message = {
                        "role": "system",
                        "content": self._NUDGE_INSTRUCTION,
                    }
                    self.messages.append(nudge_message)
                    continue

                reason_suffix = f" ({done_reason})" if done_reason else ""
                if not content.strip():
                    self.emit(
                        "warning",
                        f"Modelo encerrou sem ferramentas e sem resposta{reason_suffix}."
                    )
                self.emit("final", f"Tarefa finalizada{reason_suffix}.")
                return content

            for call in tool_calls:

                function = (
                    call.get("function")
                    if isinstance(call, dict)
                    else None
                )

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

                    self.emit(
                        "tool_error",
                        f"{tool_name} -> {parse_error}"
                    )

                    self._append_tool_message(tool_name, result)
                    continue

                signature = self._call_signature(tool_name, arguments)

                if signature == last_call_signature:
                    identical_calls += 1
                else:
                    last_call_signature = signature
                    identical_calls = 1

                if identical_calls >= self.MAX_IDENTICAL_TOOL_CALLS:

                    loop_corrections += 1

                    if loop_corrections > self.MAX_LOOP_CORRECTIONS:

                        result = (
                            f"Erro: loop detectado em {tool_name}; "
                            "a tarefa foi interrompida."
                        )

                        self._append_tool_message(tool_name, result)

                        self.emit(
                            "warning",
                            f"Loop detectado: {tool_name} foi chamada "
                            f"{identical_calls} vezes com os mesmos "
                            "argumentos; a tarefa foi interrompida."
                        )

                        return (
                            f"Loop de ferramentas detectado: {tool_name} foi "
                            "chamada repetidamente com os mesmos argumentos "
                            "sem progresso. A tarefa foi interrompida."
                        )

                    result = (
                        f"Erro: chamada idêntica de {tool_name} já executada "
                        f"{identical_calls - 1} vez(es) com os mesmos "
                        "argumentos, sem progresso. Não repita esta chamada: "
                        "use o resultado anterior ou mude de estratégia."
                    )

                    self.emit(
                        "warning",
                        f"{tool_name} repetida sem progresso."
                    )

                    self._append_tool_message(tool_name, result)
                    continue

                self.emit(
                    "tool_start",
                    self._summarize_arguments(tool_name, arguments)
                )

                try:
                    if self.tools is None:
                        raise RuntimeError(
                            "Nenhuma ferramenta configurada."
                        )

                    result = self.tools.execute(tool_name, arguments)

                except Exception as error:  # noqa: BLE001 - falha de ferramenta deve voltar ao modelo
                    result = f"Erro: ferramenta {tool_name}: {error}"

                result_text = str(result)

                if self._is_error_result(result_text):
                    self.emit(
                        "tool_error",
                        f"{tool_name} -> "
                        f"{self._summarize_result(result_text)}"
                    )
                else:
                    self.emit(
                        "tool_end",
                        f"{tool_name} -> "
                        f"{self._summarize_result(result_text)}"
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
