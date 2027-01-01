#!/usr/bin/env python3

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import ClassVar

import requests
from dotenv import load_dotenv
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header, Input, RichLog, Static

# ============================================================
# CARREGAMENTO DO .ENV
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(ENV_PATH)


def get_env(name: str, default: str = "") -> str:
    # Valor vazio conta como não definido, igual ao AgentCore e ao README:
    # `TEMPERATURE=` no .env não pode derrubar a aplicação com um erro de
    # configuração enquanto o agente usa o padrão para o mesmo caso.
    return os.getenv(name, default).strip() or default


def get_int_env(name: str, default: int) -> int:
    raw = get_env(name, str(default))

    try:
        return int(raw)
    except ValueError as error:
        raise ValueError(
            f"{name} deve ser um número inteiro válido."
        ) from error


def get_float_env(name: str, default: float) -> float:
    raw = get_env(name, str(default))

    try:
        return float(raw)
    except ValueError as error:
        raise ValueError(
            f"{name} deve ser um número válido."
        ) from error


def normalize_model_name(name: str) -> str:
    name = name.strip()
    last_slash = name.rfind("/")
    last_colon = name.rfind(":")

    if last_colon <= last_slash:
        return f"{name}:latest"

    return name


# Códigos HTTP que indicam servidor reiniciando, modelo ainda carregando ou
# limite de requisição momentâneo: vale repetir a requisição.
RETRYABLE_STATUS_CODES = frozenset({408, 429, 500, 502, 503, 504})


class _TransientChatError(RuntimeError):
    """Falha temporária ao falar com o Ollama; a requisição pode ser repetida."""


# ============================================================
# TORX AI - CHATBOT
# ============================================================

class TorxChatApp(App):

    TITLE = "Torx AI"
    SUB_TITLE = "Chatbot Local"

    # Janela de contexto pedida ao Ollama em cada requisição. Sem num_ctx
    # explícito o servidor usa o do modelo e apara o prompt por conta própria,
    # sem o chat saber o que foi descartado. O padrão acompanha o num_ctx do
    # Torx_Configs (Modelfile do Torx-Chat).
    NUM_CTX = 2048
    # Estimativa conservadora de caracteres por token usada para derivar o
    # orçamento de histórico a partir de num_ctx.
    CHARS_PER_TOKEN = 3
    CONTEXT_BUDGET_RATIO = 0.75
    MAX_CONTEXT_CHARS = int(NUM_CTX * CHARS_PER_TOKEN * CONTEXT_BUDGET_RATIO)
    KEEP_RECENT_MESSAGES = 2
    MAX_RETRIES = 2
    RETRY_BACKOFF_SECONDS = 1.0

    CSS = """
    Screen {
        background: #0b0f19;
        color: #e2e8f0;
    }

    Header {
        background: #111827;
        color: #22d3ee;
    }

    Footer {
        background: #111827;
    }

    #main-container {
        height: 1fr;
    }

    #sidebar {
        width: 34;
        background: #111827;
        border-right: solid #263449;
        padding: 1 2;
    }

    #brand {
        color: #22d3ee;
        text-style: bold;
        margin-bottom: 1;
    }

    .section-title {
        color: #60a5fa;
        text-style: bold;
        margin-top: 1;
        margin-bottom: 1;
    }

    .info {
        color: #94a3b8;
        margin-bottom: 1;
    }

    #chat-panel {
        width: 1fr;
        padding: 1 2;
    }

    #chat-title {
        color: #22d3ee;
        text-style: bold;
        margin-bottom: 1;
    }

    #chat-log {
        height: 1fr;
        border: solid #263449;
        background: #0f172a;
        padding: 1;
    }

    #status {
        height: 1;
        color: #4ade80;
        margin-top: 1;
    }

    #prompt {
        margin-top: 1;
        border: solid #2563eb;
        background: #111827;
    }

    #prompt:focus {
        border: solid #22d3ee;
    }
    """

    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [  # type: ignore[assignment]
        ("ctrl+c", "quit", "Sair"),
        ("ctrl+l", "clear_chat", "Limpar"),
        ("ctrl+r", "reset_chat", "Resetar"),
    ]

    # ========================================================
    # INICIALIZAÇÃO
    # ========================================================

    @classmethod
    def default_context_budget(cls, num_ctx: int) -> int:
        """Orçamento de histórico que cabe na janela pedida ao Ollama.

        Um orçamento maior que a janela faria o servidor aparar o prompt sem o
        chat saber, então o padrão é derivado de `num_ctx`.
        """

        return int(num_ctx * cls.CHARS_PER_TOKEN * cls.CONTEXT_BUDGET_RATIO)

    def __init__(self):

        super().__init__()

        self.provider = get_env(
            "LLM_PROVIDER",
            "ollama"
        ).lower()

        self.model = get_env(
            "LLM_MODEL"
        )

        self.base_url = get_env(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        ).rstrip("/")

        self.chatbot_name = get_env(
            "CHATBOT_NAME",
            "Torx AI"
        )

        self.system_prompt = (
            get_env("AGENT_SYSTEM_PROMPT_CHATBOT")
            or get_env("AGENT_SYSTEM_PROMPT_CHABOT")
        )

        self.temperature = get_float_env("TEMPERATURE", 0.7)
        self.max_tokens = get_int_env("MAX_TOKENS", 2048)
        self.num_ctx = get_int_env("CHAT_NUM_CTX", self.NUM_CTX)
        self.max_context_chars = get_int_env(
            "CHAT_MAX_CONTEXT_CHARS",
            self.default_context_budget(self.num_ctx)
        )
        self.max_retries = get_int_env(
            "CHAT_MAX_RETRIES",
            self.MAX_RETRIES
        )
        self.retry_backoff = get_float_env(
            "CHAT_RETRY_BACKOFF",
            self.RETRY_BACKOFF_SECONDS
        )

        if self.provider != "ollama":
            raise RuntimeError(
                f"Provedor não suportado: {self.provider}"
            )

        if not self.model:
            raise ValueError(
                "LLM_MODEL não foi definido no .env."
            )

        if not self.base_url:
            raise ValueError(
                "OLLAMA_BASE_URL não foi definido no .env."
            )

        if not self.chatbot_name:
            raise ValueError(
                "CHATBOT_NAME não foi definido no .env."
            )

        if not self.system_prompt:
            raise ValueError(
                "AGENT_SYSTEM_PROMPT_CHATBOT não foi definido no .env "
                "(a grafia legada AGENT_SYSTEM_PROMPT_CHABOT também é aceita)."
            )

        if not 0 <= self.temperature <= 2:
            raise ValueError(
                "TEMPERATURE deve estar entre 0 e 2."
            )

        if self.max_tokens <= 0:
            raise ValueError(
                "MAX_TOKENS deve ser positivo."
            )

        if self.num_ctx <= 0:
            raise ValueError(
                "CHAT_NUM_CTX deve ser positivo."
            )

        if self.max_context_chars <= 0:
            raise ValueError(
                "CHAT_MAX_CONTEXT_CHARS deve ser positivo."
            )

        if self.max_retries < 0:
            raise ValueError(
                "CHAT_MAX_RETRIES não pode ser negativo."
            )

        if self.retry_backoff < 0:
            raise ValueError(
                "CHAT_RETRY_BACKOFF não pode ser negativo."
            )


        self.messages = []
        self.model_request_retries = 0
        self.busy = False

    # ========================================================
    # INTERFACE
    # ========================================================

    def compose(self) -> ComposeResult:

        yield Header()

        with Horizontal(id="main-container"):

            with Vertical(id="sidebar"):

                yield Static(
                    "◆ TORX AI",
                    id="brand"
                )

                yield Static(
                    "CHATBOT",
                    classes="section-title"
                )

                yield Static(
                    self.chatbot_name,
                    classes="info"
                )

                yield Static(
                    "MODELO",
                    classes="section-title"
                )

                yield Static(
                    self.model,
                    classes="info",
                    id="model-info"
                )

                yield Static(
                    "COMANDOS",
                    classes="section-title"
                )

                yield Static(
                    "/help   mostrar ajuda\n"
                    "/clear  limpar tela\n"
                    "/reset  resetar conversa\n"
                    "/model  mostrar modelo\n"
                    "/exit   sair",
                    classes="info"
                )

            with Vertical(id="chat-panel"):

                yield Static(
                    "CHAT",
                    id="chat-title"
                )

                yield RichLog(
                    id="chat-log",
                    wrap=True,
                    markup=False,
                    highlight=False,
                    auto_scroll=True
                )

                yield Static(
                    "● STARTING...",
                    id="status"
                )

                yield Input(
                    placeholder="Digite sua mensagem...",
                    id="prompt"
                )

        yield Footer()

    # ========================================================
    # INICIALIZAÇÃO DA INTERFACE
    # ========================================================

    async def on_mount(self):

        self.write_log(
            "SYSTEM",
            "Chatbot inicializado.",
            "bold green"
        )

        self.write_log(
            "SYSTEM",
            f"Modelo carregado: {self.model}",
            "cyan"
        )

        self.write_log(
            self.chatbot_name.upper(),
            "Olá! Como posso ajudar?",
            "bold white"
        )

        self.query_one(
            "#prompt",
            Input
        ).focus()

        self.run_worker(
            self.check_ollama(),
            exclusive=False,
            thread=False
        )

    # ========================================================
    # LOG
    # ========================================================

    def write_log(
        self,
        author: str,
        message: str,
        style: str = "white"
    ):

        log = self.query_one(
            "#chat-log",
            RichLog
        )

        log.write(
            Text(
                f"\n{author} > ",
                style="bold " + style
            )
        )

        log.write(
            Text(
                str(message),
                style=style
            )
        )

    # ========================================================
    # STATUS
    # ========================================================

    def set_status(
        self,
        message: str,
        color: str = "green"
    ):

        status = self.query_one(
            "#status",
            Static
        )

        status.update(
            Text(
                f"● {message}",
                style=color
            )
        )

    # ========================================================
    # VERIFICAR O OLLAMA
    # ========================================================

    async def check_ollama(self):

        try:

            def check():

                response = requests.get(
                    f"{self.base_url}/api/tags",
                    timeout=10
                )

                response.raise_for_status()

                return response.json()

            data = await asyncio.to_thread(check)

            if not isinstance(data, dict):
                raise ValueError(  # noqa: TRY004 - validação de resposta da API
                    "Resposta inválida do Ollama."
                )

            raw_models = data.get("models", [])

            if not isinstance(raw_models, list):
                raise ValueError(  # noqa: TRY004 - validação de resposta da API
                    "Resposta inválida do Ollama."
                )

            models = [
                item["name"].strip()
                for item in raw_models
                if isinstance(item, dict)
                and isinstance(item.get("name"), str)
                and item["name"].strip()
            ]

            self.set_status(
                "CONNECTED",
                "#4ade80"
            )

            self.write_log(
                "SYSTEM",
                "Conexão com Ollama estabelecida.",
                "green"
            )

            available_names = {
                normalize_model_name(name) for name in models
            }

            available = (
                normalize_model_name(self.model) in available_names
            )

            if not available:

                self.write_log(
                    "WARNING",
                    f"Modelo configurado não encontrado: {self.model}",
                    "yellow"
                )

                self.write_log(
                    "SYSTEM",
                    "Verifique o modelo com: ollama list",
                    "yellow"
                )

        except ValueError:

            self.set_status(
                "INVALID RESPONSE",
                "#ef4444"
            )

            self.write_log(
                "ERROR",
                "Resposta inválida recebida do Ollama.",
                "bold red"
            )

        except requests.exceptions.RequestException:

            self.set_status(
                "OLLAMA OFFLINE",
                "#ef4444"
            )

            self.write_log(
                "ERROR",
                f"Não foi possível conectar ao Ollama: {self.base_url}",
                "bold red"
            )

    # ========================================================
    # LIMPAR TELA
    # ========================================================

    def action_clear_chat(self):

        self.query_one(
            "#chat-log",
            RichLog
        ).clear()

        if not self.busy:
            self.set_status("READY")

    # ========================================================
    # RESETAR CONVERSA
    # ========================================================

    def action_reset_chat(self):

        if self.busy:
            self.write_log(
                "SYSTEM",
                "Aguarde a resposta atual terminar antes de resetar a conversa.",
                "yellow"
            )
            return

        self.reset_messages()

        self.query_one(
            "#chat-log",
            RichLog
        ).clear()

        self.write_log(
            "SYSTEM",
            "Histórico da conversa resetado.",
            "yellow"
        )

        self.set_status("READY")

    def reset_messages(self):

        self.messages = []

    def history_size(self):

        size = len(self.system_prompt)

        return size + sum(
            len(str(message.get("content", "")))
            for message in self.messages
        )

    def trim_history(self):
        """Descarta as mensagens mais antigas quando o histórico cresce demais.

        Sem esse limite o histórico poderia passar da janela do modelo e o
        Ollama responderia com erro no meio da conversa. A resposta que ficou
        órfã do turno removido também é descartada, para o histórico sempre
        começar em uma mensagem do usuário.
        """

        dropped = 0

        while (
            len(self.messages) > self.KEEP_RECENT_MESSAGES
            and self.history_size() > self.max_context_chars
        ):
            del self.messages[0]
            dropped += 1

            while (
                len(self.messages) > 1
                and self.messages[0].get("role") == "assistant"
            ):
                del self.messages[0]
                dropped += 1

        return dropped

    # ========================================================
    # RECEBER MENSAGENS
    # ========================================================

    async def on_input_submitted(
        self,
        event: Input.Submitted
    ):

        prompt = event.value.strip()

        event.input.value = ""

        if not prompt:
            return

        command = prompt.lower()

        if command in (
            "/exit",
            "/quit",
            "exit",
            "quit"
        ):

            self.exit()
            return

        if command == "/clear":

            self.action_clear_chat()
            return

        if command == "/reset":

            self.action_reset_chat()
            return

        if command == "/help":

            self.write_log(
                "HELP",
                "/help   mostrar ajuda\n"
                "/clear  limpar tela\n"
                "/reset  resetar conversa\n"
                "/model  mostrar modelo\n"
                "/exit   sair\n"
                "Ctrl+L  limpar tela\n"
                "Ctrl+R  resetar conversa",
                "cyan"
            )

            return

        if command == "/model":

            self.write_log(
                "SYSTEM",
                f"Modelo: {self.model}",
                "cyan"
            )

            return

        if self.busy:

            self.write_log(
                "SYSTEM",
                "Aguarde a resposta atual terminar.",
                "yellow"
            )

            return

        self.write_log(
            "YOU",
            prompt,
            "bold cyan"
        )

        self.busy = True

        self.query_one(
            "#prompt",
            Input
        ).disabled = True

        self.set_status(
            "THINKING...",
            "#f59e0b"
        )

        self.run_worker(
            self.ask_model(prompt),
            exclusive=False,
            thread=False
        )

    # ========================================================
    # EXECUTAR CHATBOT
    # ========================================================

    async def ask_model(self, prompt: str):

        try:

            answer = await self._request_chat(prompt)

            self.write_log(
                self.chatbot_name.upper(),
                answer,
                "white"
            )

            self.set_status(
                "READY",
                "#4ade80"
            )

        except requests.exceptions.ConnectionError:

            self.write_log(
                "ERROR",
                "Não foi possível conectar ao Ollama.",
                "bold red"
            )

            self.set_status(
                "CONNECTION ERROR",
                "#ef4444"
            )

        except requests.exceptions.Timeout:

            self.write_log(
                "ERROR",
                "Tempo limite excedido.",
                "bold red"
            )

            self.set_status(
                "TIMEOUT",
                "#ef4444"
            )

        except requests.exceptions.HTTPError as error:

            self.write_log(
                "ERROR",
                f"Erro HTTP: {error}",
                "bold red"
            )

            self.set_status(
                "HTTP ERROR",
                "#ef4444"
            )

        except Exception as error:  # noqa: BLE001 - erro inesperado precisa ser exibido na UI

            self.write_log(
                "ERROR",
                str(error),
                "bold red"
            )

            self.set_status(
                "ERROR",
                "#ef4444"
            )

        finally:

            self.busy = False

            if self.is_running:
                input_widget = self.query_one(
                    "#prompt",
                    Input
                )
                input_widget.disabled = False
                input_widget.focus()

    # ========================================================
    # COMUNICAÇÃO COM O OLLAMA
    # ========================================================

    @staticmethod
    def _is_transient(error):

        if isinstance(error, _TransientChatError):
            return True

        if isinstance(error, requests.exceptions.HTTPError):
            status = getattr(
                getattr(error, "response", None),
                "status_code",
                None
            )

            return status in RETRYABLE_STATUS_CODES

        return isinstance(
            error,
            (
                requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
                requests.exceptions.ChunkedEncodingError,
            )
        )

    def _notify_retry(self, error, attempt, attempts, delay):

        # A UI pode não estar montada (uso programático/testes): o aviso é
        # apenas informativo e não pode derrubar a requisição.
        if not self.is_running:
            return

        self.write_log(
            "WARNING",
            f"Falha temporária ao contatar o Ollama "
            f"(tentativa {attempt}/{attempts}): {error} "
            f"Nova tentativa em {delay:.1f}s.",
            "yellow"
        )

        self.set_status(
            "RECONNECTING...",
            "#f59e0b"
        )

    async def _request_chat_with_retries(self, messages):

        attempts = self.max_retries + 1

        for attempt in range(1, attempts + 1):

            try:
                return await asyncio.to_thread(self._post_chat, messages)

            except Exception as error:

                if not self._is_transient(error) or attempt >= attempts:
                    raise

                delay = self.retry_backoff * (2 ** (attempt - 1))
                self.model_request_retries += 1

                self._notify_retry(error, attempt, attempts, delay)

                if delay > 0:
                    await asyncio.sleep(delay)

        raise RuntimeError(  # pragma: no cover - inalcançável
            "Nenhuma tentativa de requisição foi executada."
        )

    def _post_chat(self, messages):
        """Executa uma requisição de streaming ao Ollama e devolve o texto."""

        response = requests.post(
            f"{self.base_url}/api/chat",

            json={
                "model": self.model,
                "messages": messages,
                "stream": True,

                "options": {
                    "temperature": self.temperature,
                    "num_predict": self.max_tokens,
                    "num_ctx": self.num_ctx
                }
            },

            stream=True,
            timeout=(10, 180)
        )

        # close() também precisa rodar quando raise_for_status() falha;
        # sem isso a conexão do stream fica presa no pool a cada erro HTTP.
        try:

            response.raise_for_status()

            chunks = []
            completed = False

            for line in response.iter_lines():

                if not line:
                    continue

                try:
                    data = json.loads(line)
                except json.JSONDecodeError as error:
                    # Linha ilegível: corpo truncado ou página de erro de
                    # um proxy. O turno precisa ser descartado inteiro.
                    raise _TransientChatError(
                        "A resposta do Ollama foi interrompida antes do "
                        "fim; tente novamente."
                    ) from error

                if not isinstance(data, dict):
                    raise RuntimeError(  # noqa: TRY004 - validação de resposta da API
                        "Resposta inválida recebida do Ollama."
                    )

                if data.get("error"):
                    raise RuntimeError(
                        f"Erro do Ollama: {data['error']}"
                    )

                message = data.get("message", {})

                content = (
                    message.get("content", "")
                    if isinstance(message, dict)
                    else ""
                )

                if isinstance(content, str) and content:
                    chunks.append(content)

                if data.get("done", False):
                    completed = True
                    break

            # O Ollama sempre encerra o stream com "done". Sem esse
            # marcador a conexão caiu no meio da geração: guardar o texto
            # parcial como resposta faria a conversa seguir com um turno
            # incompleto.
            if not completed:
                raise _TransientChatError(
                    "A resposta do Ollama foi interrompida antes do fim; "
                    "tente novamente."
                )

            return "".join(chunks).strip()

        finally:

            response.close()

    async def _request_chat(self, prompt: str):

        user_message = {
            "role": "user",
            "content": prompt
        }

        self.messages.append(user_message)

        self.trim_history()

        # SYSTEM PROMPT DO .ENV
        # É ENVIADO EM TODAS AS REQUISIÇÕES.

        messages = [
            {
                "role": "system",
                "content": self.system_prompt
            },
            *self.messages
        ]

        try:

            answer = await self._request_chat_with_retries(messages)

            if not answer:
                answer = "(sem resposta)"

            self.messages.append(
                {
                    "role": "assistant",
                    "content": answer
                }
            )

            return answer

        except Exception:

            if (
                self.messages
                and self.messages[-1] is user_message
            ):

                self.messages.pop()

            raise


# ============================================================
# EXECUTAR APLICAÇÃO
# ============================================================

def main():  # pragma: no cover - ponto de entrada da UI

    try:
        app = TorxChatApp()
    except (RuntimeError, ValueError) as error:
        print(
            f"[TORX] Erro de configuração: {error}",
            file=sys.stderr
        )
        raise SystemExit(1) from error

    app.run()


if __name__ == "__main__":

    main()
