#!/usr/bin/env python3
import asyncio
import os
import sys
import threading
import time
from pathlib import Path
from typing import ClassVar

from dotenv import load_dotenv
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Footer, Header, Input, Markdown, Static

from .core import AgentCore, AgentEvent, sanitize_text
from .tools import Tools
from .workspace import Workspace

# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

ENV_PATH = BASE_DIR.parent / ".env"

if not ENV_PATH.exists():
    ENV_PATH = BASE_DIR / ".env"

load_dotenv(ENV_PATH, override=False)


def get_env(name, default=""):
    # Valor vazio conta como não definido, igual ao AgentCore e ao README:
    # `MAX_ITERATIONS=` no .env não pode derrubar a aplicação com um erro de
    # configuração enquanto o agente usa o padrão para o mesmo caso.
    return os.getenv(name, default).strip() or default


def get_int_env(name, default):
    raw = get_env(name, str(default))

    try:
        return int(raw)
    except ValueError as error:
        raise ValueError(
            f"{name} deve ser um número inteiro válido."
        ) from error


def require_int_env(name, min_value=1):
    raw = os.getenv(name)

    if raw is None or not raw.strip():
        raise ValueError(
            f"{name} é obrigatório e deve estar definido no .env."
        )

    try:
        value = int(raw.strip())
    except ValueError as error:
        raise ValueError(
            f"{name} deve ser um número inteiro válido."
        ) from error

    if value < min_value:
        raise ValueError(
            f"{name} deve ser maior ou igual a {min_value}."
        )

    return value


def get_float_env(name, default):
    raw = get_env(name, str(default))

    try:
        return float(raw)
    except ValueError as error:
        raise ValueError(
            f"{name} deve ser um número válido."
        ) from error


# ============================================================
# APPLICATION
# ============================================================

class TorxApp(App):

    TITLE = "TORX-CODER"
    SUB_TITLE = "Autonomous Coding Agent"

    CSS = """
    Screen {
        background: #0b0f19;
        color: #e2e8f0;
    }

    Header {
        background: #111827;
        color: #4ade80;
        border-bottom: solid #263449;
    }

    Header .title {
        color: #4ade80;
    }

    Footer {
        background: #111827;
        border-top: solid #263449;
    }

    Footer .content {
        color: #f1f5f9;
    }

    #main-container {
        height: 1fr;
        background: #0b0f19;
    }

    #sidebar {
        width: 36;
        background: #111827;
        border-right: solid #263449;
        padding: 2 3;
        min-height: 100vh;
        overflow-y: auto;
    }

    #sidebar Static:hover {
        background: #1a2232;
    }

    #brand {
        color: #4ade80;
        text-style: bold;
        margin-bottom: 2;
        padding-bottom: 2;
        border-bottom: solid #263449;
    }

    #model-info {
        margin-top: 2;
    }

    #sidebar Static:last-child {
        margin-top: 2;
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

    #file-list {
        color: #cbd5e1;
        height: 1fr;
        overflow-y: auto;
    }

    #file-list Static {
        margin: 1 0;
        padding: 1;
    }

    #file-list Static:hover {
        background: #1a2232;
        color: #cbd5e1;
    }

    #file-list Static.--selected {
        background: #4ade80;
        color: #0b0f19;
    }

    #chat-panel {
        width: 1fr;
        min-width: 0;
        background: #0b0f19;
        padding: 1 2;
    }

    #chat-title {
        color: #4ade80;
        text-style: bold;
        margin-bottom: 1;
    }

    #chat-log {
        height: 1fr;
        width: 1fr;
        min-width: 0;
        background: #1a2232;
        border: solid #263449;
        padding: 1 2;
        overflow-y: auto;
    }

    #chat-log Static {
        height: auto;
        margin-bottom: 1;
    }

    #chat-log Markdown {
        height: auto;
        margin-bottom: 1;
        padding: 0;
    }

    #chat-log .thinking-md {
        color: #67e8f9;
    }

    #chat-log .response-md {
        color: #f8fafc;
    }

    #status {
        height: 1;
        color: #4ade80;
        margin-top: 1;
        padding: 0 1;
    }

    #prompt {
        border: solid #60a5fa;
        background: #111827;
        color: #f1f5f9;
        width: 1fr;
    }

    #prompt:focus {
        border: solid #4ade80;
        background: #1a2232;
    }

    #prompt:disabled {
        opacity: 0.5;
    }

    Static,
    Input {
        transition:
            background 150ms out_cubic,
            border 150ms out_cubic,
            color 150ms out_cubic;
    }
    """

    MAX_FILE_LIST_ENTRIES = 50
    STREAM_FLUSH_INTERVAL = 0.05

    BINDINGS: ClassVar[
        list[Binding | tuple[str, str] | tuple[str, str, str]]
    ] = [
        ("ctrl+c", "quit", "Sair"),
        ("ctrl+l", "clear_chat", "Limpar"),
        ("ctrl+r", "refresh_files", "Atualizar arquivos"),
    ]

    def __init__(self):
        super().__init__()

        self._stream_buffer = ""
        self._stream_started = False
        self._stream_widget: Markdown | None = None
        self._last_stream_flush = 0.0

        self._thinking_buffer = ""
        self._thinking_started = False
        self._thinking_widget: Static | None = None
        self._last_thinking_flush = 0.0

        self.provider = get_env(
            "LLM_PROVIDER", "ollama"
        ).lower()

        if self.provider != "ollama":
            raise RuntimeError(
                f"Provedor não suportado: {self.provider}"
            )

        self.model = get_env("AGENT_MODEL") or get_env(
            "LLM_MODEL", "qwen2.5-coder:3b"
        )

        if not self.model:
            raise ValueError(
                "AGENT_MODEL não foi definido no .env."
            )

        self.base_url = get_env(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        ).rstrip("/")

        if not self.base_url:
            raise ValueError(
                "OLLAMA_BASE_URL não foi definido no .env."
            )

        self.max_iterations = get_int_env(
            "MAX_ITERATIONS", 10
        )

        self.temperature = get_float_env(
            "TEMPERATURE", 0.2
        )

        self.num_ctx = require_int_env(
            "OLLAMA_NUM_CTX",
            min_value=512
        )

        self.num_predict = require_int_env(
            "OLLAMA_NUM_PREDICT",
            min_value=1
        )

        if self.max_iterations <= 0:
            raise ValueError(
                "MAX_ITERATIONS deve ser positivo."
            )

        if not 0 <= self.temperature <= 2:
            raise ValueError(
                "TEMPERATURE deve estar entre 0 e 2."
            )

        self.system_prompt = (
            get_env("AGENT_SYSTEM_PROMPT") or None
        )

        self.workspace = Workspace()
        self.tools = Tools(self.workspace)

        self.agent = AgentCore(
            model=self.model,
            base_url=self.base_url,
            tools=self.tools,
            max_iterations=self.max_iterations,
            temperature=self.temperature,
            system_prompt=self.system_prompt,
            on_event=self.on_agent_event,
            num_ctx=self.num_ctx,
            num_predict=self.num_predict,
        )

        self.busy = False
        self._ui_thread_id = threading.get_ident()

    # ========================================================
    # INTERFACE
    # ========================================================

    def compose(self) -> ComposeResult:

        yield Header()

        with Horizontal(id="main-container"):

            with Vertical(id="sidebar"):

                yield Static(
                    "◆ TORX-CODER",
                    id="brand"
                )

                yield Static(
                    "MODEL INFORMATION",
                    classes="section-title"
                )

                yield Static(
                    f"Provider: {self.provider}\n"
                    f"Model: {self.model}\n"
                    f"Context: {self.num_ctx}\n"
                    f"Predict: {self.num_predict}",
                    id="model-info",
                    classes="info"
                )

                yield Static(
                    "WORKSPACE",
                    classes="section-title"
                )

                yield Static(
                    str(self.workspace.root),
                    classes="info"
                )

                yield Static(
                    "PROJECT FILES",
                    classes="section-title"
                )

                yield Static(
                    "Loading...",
                    id="file-list"
                )

            with Vertical(id="chat-panel"):

                yield Static(
                    "CHAT / AGENT SESSION",
                    id="chat-title"
                )

                yield VerticalScroll(id="chat-log")

                yield Static(
                    "● READY",
                    id="status"
                )

                yield Input(
                    placeholder="Digite uma tarefa para o Torx...",
                    id="prompt"
                )

        yield Footer()

    # ========================================================
    # STARTUP
    # ========================================================

    def on_mount(self):

        self._ui_thread_id = threading.get_ident()

        self.write_log(
            "SYSTEM",
            "Torx-Coder inicializado.",
            "bold green"
        )

        self.write_log(
            "SYSTEM",
            f"Modelo: {self.model}",
            "cyan"
        )

        self.write_log(
            "SYSTEM",
            f"Contexto: {self.num_ctx} | Max Predict: {self.num_predict}",
            "cyan"
        )

        self.write_log(
            "SYSTEM",
            f"Workspace: {self.workspace.root}",
            "dim"
        )

        self.write_log(
            "TORX",
            "Olá! Sou o Torx-Coder. O que vamos construir hoje?",
            "bold white"
        )

        self.refresh_file_list()

        self.query_one("#prompt", Input).focus()

    # ========================================================
    # LOGGING & MARKDOWN HELPERS
    # ========================================================

    def _append_widget(self, widget, scroll: bool = True):
        log = self.query_one("#chat-log", VerticalScroll)
        log.mount(widget)
        if scroll:
            log.scroll_end(animate=False)

    async def _replace_in_place_with_markdown(
        self,
        widget: Static | None,
        raw_text: str,
        classes: str,
    ):
        """Substitui o widget no MESMO lugar da árvore sem mover para o fim."""
        if not self.is_running or widget is None or not widget.is_mounted:
            return

        cleaned = sanitize_text(raw_text).strip()
        if not cleaned:
            await widget.remove()
            return

        log = self.query_one("#chat-log", VerticalScroll)
        md = Markdown(cleaned, classes=classes)
        await log.mount(md, before=widget)
        await widget.remove()
        log.scroll_end(animate=False)

    def _update_markdown_widget(self, widget: Markdown | None, raw_text: str):
        if widget is None or not self.is_running or not widget.is_mounted:
            return

        cleaned = sanitize_text(raw_text)
        result = widget.update(cleaned)
        if asyncio.iscoroutine(result):
            asyncio.create_task(result)

    def _close_thinking_block(self):
        """Encerra o bloco de pensamento atual convertendo-o para Markdown."""
        if not self._thinking_started:
            return

        thinking_widget = self._thinking_widget
        thinking_text = self._thinking_buffer
        self._thinking_started = False
        self._thinking_widget = None
        self._thinking_buffer = ""
        self._last_thinking_flush = 0.0

        self.call_later(
            self._replace_in_place_with_markdown,
            thinking_widget,
            thinking_text,
            "thinking-md",
        )

    def _reset_stream_state(self):
        """Reseta buffers e flags de streaming entre etapas ou turnos."""
        self._stream_buffer = ""
        self._stream_started = False
        self._stream_widget = None
        self._last_stream_flush = 0.0

        self._thinking_buffer = ""
        self._thinking_started = False
        self._thinking_widget = None
        self._last_thinking_flush = 0.0

    def write_log(self, author, message, style="white"):
        text = Text()
        text.append(f"\n{sanitize_text(author)} > ", style="bold " + style)
        text.append(sanitize_text(message), style=style)
        self._append_widget(Static(text, markup=False))

    def write_markdown_response(self, message, classes="response-md"):
        cleaned = sanitize_text(message)
        md_widget = Markdown(cleaned, classes=classes)
        self._append_widget(md_widget)

    def set_status(self, message, color="green"):

        status = self.query_one("#status", Static)

        status.update(
            Text(
                f"● {message}",
                style=color
            )
        )

    # ========================================================
    # AGENT EVENTS
    # ========================================================

    def on_agent_event(self, event: AgentEvent):

        if not self.is_running:
            return

        if threading.get_ident() == self._ui_thread_id:
            self.log_agent_event(event)
            return

        try:
            self.call_from_thread(
                self.log_agent_event,
                event
            )
        except RuntimeError:
            pass

    # ========================================================
    # THINKING STREAM (NOVO BLOCO EMBAIXO A CADA NOVA ETAPA)
    # ========================================================

    def handle_thinking_delta(self, content):
        if not content:
            return

        log = self.query_one("#chat-log", VerticalScroll)

        if not self._thinking_started:
            self._thinking_started = True
            self._thinking_buffer = ""
            self._last_thinking_flush = 0.0

            header = Text()
            header.append("\n🧠 TORX THINKING\n", style="bold cyan")
            header.append("────────────────────────────", style="dim cyan")
            log.mount(Static(header, markup=False))

            self._thinking_widget = Static("", markup=False)
            log.mount(self._thinking_widget)

        self._thinking_buffer += content
        now = time.monotonic()

        if (
            self._thinking_widget is not None
            and (now - self._last_thinking_flush) >= self.STREAM_FLUSH_INTERVAL
        ):
            self._last_thinking_flush = now
            self._thinking_widget.update(
                Text(sanitize_text(self._thinking_buffer), style="dim cyan")
            )
            log.scroll_end(animate=False)

        self.set_status("TORX IS THINKING...", "yellow")

    def _finish_thinking_block(self):
        """Converte o bloco de thinking ao vivo em Markdown e fecha o estado."""

        if not self._thinking_started:
            return

        widget = self._thinking_widget
        text = self._thinking_buffer

        self._thinking_started = False
        self._thinking_widget = None
        self._thinking_buffer = ""
        self._last_thinking_flush = 0.0

        self.call_later(
            self._replace_in_place_with_markdown,
            widget,
            text,
            "thinking-md",
        )

    def _finish_response_block(self):
        """Fecha o bloco de resposta atual.

        Cada resposta do modelo é um bloco próprio: sem fechar o bloco quando
        uma ferramenta roda, o texto anterior à ferramenta e a resposta final
        ficariam colados no mesmo Markdown, sem separador nem prefixo.
        """

        if self._stream_started:
            # A atualização é limitada por tempo e o widget acabou de ser
            # montado, então o último trecho é gravado depois do próximo
            # refresh, quando o widget já está na árvore.
            self.call_after_refresh(
                self._update_markdown_widget,
                self._stream_widget,
                self._stream_buffer,
            )

        self._stream_buffer = ""
        self._stream_started = False
        self._stream_widget = None
        self._last_stream_flush = 0.0

    # ========================================================
    # ASSISTANT STREAM (RESPOSTA DEFINITIVA)
    # ========================================================

    def handle_assistant_delta(self, content):
        if not content:
            return

        log = self.query_one("#chat-log", VerticalScroll)

        if not self._stream_started:
            had_thinking = self._thinking_started
            if had_thinking:
                self._close_thinking_block()

            self._stream_started = True
            self._stream_buffer = ""
            self._last_stream_flush = 0.0

            # Capturado antes do reset: o separador só aparece quando houve
            # bloco de thinking renderizado logo antes da resposta.
            had_thinking = self._thinking_started

            if had_thinking:
                self._finish_thinking_block()

            prefix = Text()
            if had_thinking:
                prefix.append("\n────────────────────────────\n", style="dim")
            prefix.append("\nTORX > ", style="bold white")
            log.mount(Static(prefix, markup=False))

            self._stream_widget = Markdown("", classes="response-md")
            log.mount(self._stream_widget)

        self._stream_buffer += content
        now = time.monotonic()

        if (now - self._last_stream_flush) >= self.STREAM_FLUSH_INTERVAL:
            self._last_stream_flush = now
            self._update_markdown_widget(self._stream_widget, self._stream_buffer)
            log.scroll_end(animate=False)

        self.set_status("TORX IS RESPONDING...", "cyan")

    # ========================================================
    # AGENT EVENT HANDLER
    # ========================================================

    def log_agent_event(self, event: AgentEvent):

        if event.kind == "thinking_delta":
            self.handle_thinking_delta(event.message)
            return

        if event.kind == "assistant_delta":
            self.handle_assistant_delta(event.message)
            return

        # Uma ferramenta encerra a resposta que estava sendo transmitida: o que
        # o modelo escrever depois é outra resposta e precisa de um bloco novo.
        if event.kind in ("tool_start", "tool_end", "tool_error"):
            self._finish_thinking_block()
            self._finish_response_block()
        if event.kind == "tool_start":
            # Fecha o pensamento atual antes da ferramenta e prepara o
            # próximo bloco de thinking para a próxima iteração logo abaixo.
            self._close_thinking_block()
            self._stream_started = False
            self._stream_widget = None
            self._stream_buffer = ""
            self._last_stream_flush = 0.0

        elif event.kind == "final":
            # Garante que o pensamento pare assim que a resposta definitiva encerra.
            self._close_thinking_block()
            if self._stream_started and self._stream_widget is not None:
                self._update_markdown_widget(
                    self._stream_widget,
                    self._stream_buffer,
                )

        styles = {
            "thinking": ("TORX", "dim cyan"),
            "assistant": ("TORX", "white"),
            "tool_start": ("TOOL", "bold yellow"),
            "tool_end": ("OK", "green"),
            "tool_error": ("ERRO", "bold red"),
            "warning": ("AVISO", "yellow"),
            "error": ("ERRO", "bold red"),
            "final": ("TORX", "bold green"),
        }

        author, style = styles.get(
            event.kind,
            ("TORX", "white")
        )

        self.write_log(
            author,
            event.message,
            style
        )

        if event.kind == "thinking":
            self.set_status(
                "TORX IS THINKING...",
                "yellow"
            )

        elif event.kind == "tool_start":
            self.set_status(
                "TORX IS WORKING...",
                "cyan"
            )

        elif event.kind in ("tool_end", "tool_error"):
            self.set_status(
                "TORX IS THINKING...",
                "yellow"
            )

        elif event.kind == "final":
            self.set_status(
                "TASK COMPLETED",
                "green"
            )

        elif event.kind == "warning":
            self.set_status(
                "WARNING",
                "yellow"
            )

        elif event.kind == "error":
            self.set_status(
                "ERROR",
                "red"
            )

    # ========================================================
    # FILE EXPLORER
    # ========================================================

    def format_file_list(self):

        try:
            files = self.workspace.list_files()

        except OSError as error:
            return f"Erro ao listar arquivos: {error}"

        if not files:
            return "Nenhum arquivo encontrado."

        limit = self.MAX_FILE_LIST_ENTRIES

        visible = [
            f"📄 {name}"
            for name in files[:limit]
        ]

        remaining = len(files) - len(visible)

        if remaining > 0:
            visible.append(
                f"... e {remaining} outros arquivos"
            )

        return "\n".join(visible)

    def refresh_file_list(self):

        self.query_one(
            "#file-list",
            Static
        ).update(
            self.format_file_list()
        )

    # ========================================================
    # INPUT HANDLER
    # ========================================================

    async def on_input_submitted(self, event):

        prompt = event.value.strip()

        event.input.value = ""

        if not prompt:
            return

        command = prompt.lower()

        if command in ("/exit", "/quit", "exit"):
            self.exit()
            return

        if command == "/clear":
            await self.action_clear_chat()
            return

        if command == "/help":

            self.write_log(
                "HELP",
                "/clear  - Limpar conversa\n"
                "/files  - Listar arquivos\n"
                "/refresh - Atualizar explorer\n"
                "/help   - Ajuda\n"
                "/exit   - Sair\n"
                "Ctrl+L  - Limpar chat\n"
                "Ctrl+R  - Atualizar arquivos",
                "cyan"
            )

            return

        if command == "/files":

            self.refresh_file_list()

            self.write_log(
                "SYSTEM",
                "Lista de arquivos atualizada.",
                "green"
            )

            return

        if command == "/refresh":
            self.refresh_file_list()
            return

        if self.busy:

            self.write_log(
                "SYSTEM",
                "O agente ainda está trabalhando.",
                "yellow"
            )

            return

        self.write_log(
            "YOU",
            prompt,
            "bold blue"
        )

        self.busy = True
        self._reset_stream_state()

        self.set_status(
            "TORX IS THINKING...",
            "yellow"
        )

        input_widget = self.query_one(
            "#prompt",
            Input
        )

        input_widget.disabled = True

        try:

            response = await asyncio.to_thread(
                self.agent.chat,
                prompt
            )

            if self._thinking_started:
                await self._replace_in_place_with_markdown(
                    self._thinking_widget,
                    self._thinking_buffer,
                    "thinking-md",
                )
                self._thinking_started = False
                self._thinking_widget = None
                self._thinking_buffer = ""

            if self._stream_started:
                self._finish_response_block()
            elif isinstance(response, str) and response.strip():
                self.write_markdown_response(response)

            self.refresh_file_list()

            self.set_status(
                "TASK COMPLETED",
                "green"
            )

        except Exception as error:  # noqa: BLE001 - erro inesperado precisa ser exibido na UI

            self._close_thinking_block()

            self.write_log(
                "ERROR",
                str(error),
                "bold red"
            )

            self.set_status(
                "ERROR",
                "red"
            )

        finally:

            self.busy = False
            self._reset_stream_state()

            if self.is_running:

                input_widget = self.query_one(
                    "#prompt",
                    Input
                )

                input_widget.disabled = False
                input_widget.focus()

    # ========================================================
    # ACTIONS
    # ========================================================

    async def action_clear_chat(self):

        if self.busy:

            self.write_log(
                "SYSTEM",
                "Aguarde a tarefa atual terminar antes de limpar a conversa.",
                "yellow"
            )

            return

        self.agent.reset()

        await self.query_one(
            "#chat-log",
            VerticalScroll
        ).remove_children()

        self._reset_stream_state()

        self.write_log(
            "SYSTEM",
            "Histórico da conversa limpo.",
            "green"
        )

        self.set_status("READY")

    def action_refresh_files(self):

        self.refresh_file_list()

        self.write_log(
            "SYSTEM",
            "Workspace atualizado.",
            "green"
        )


# ============================================================
# ENTRY POINT
# ============================================================

def main():

    try:
        app = TorxApp()

    except (RuntimeError, ValueError) as error:

        print(
            f"[TORX] Erro de configuração: {error}",
            file=sys.stderr
        )

        raise SystemExit(1) from error

    app.run()


if __name__ == "__main__":
    main()
