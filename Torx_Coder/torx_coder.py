#!/usr/bin/env python3
import asyncio
import os
from pathlib import Path
from typing import ClassVar

from .core import AgentCore
from dotenv import load_dotenv
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header, Input, RichLog, Static
from .tools import Tools
from .workspace import Workspace

# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

ENV_PATH = BASE_DIR.parent / ".env"

if not ENV_PATH.exists():
    ENV_PATH = BASE_DIR / ".env"

load_dotenv(ENV_PATH)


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
    }

    Footer {
        background: #111827;
    }

    #main-container {
        height: 1fr;
    }

    #sidebar {
        width: 32;
        background: #111827;
        border-right: solid #263449;
        padding: 1 2;
    }

    #brand {
        color: #4ade80;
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

    #file-list {
        color: #cbd5e1;
        height: 1fr;
        overflow-y: auto;
    }

    #chat-panel {
        width: 1fr;
        padding: 1 2;
    }

    #chat-title {
        color: #4ade80;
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

    #input-area {
        height: 3;
        margin-top: 1;
    }

    #prompt {
        border: solid #2563eb;
        background: #111827;
    }

    #prompt:focus {
        border: solid #4ade80;
    }
    """

    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [  # type: ignore[assignment]
        ("ctrl+c", "quit", "Sair"),
        ("ctrl+l", "clear_chat", "Limpar"),
        ("ctrl+r", "refresh_files", "Atualizar arquivos"),
    ]

    def __init__(self):
        super().__init__()

        self.provider = os.getenv(
            "LLM_PROVIDER", "ollama"
        ).lower()

        if self.provider != "ollama":
            raise RuntimeError(
                f"Provedor não suportado: {self.provider}"
            )

        self.model = os.getenv(
            "LLM_MODEL", "qwen2.5-coder:7b"
        )

        self.base_url = os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        )

        self.max_iterations = int(
            os.getenv("MAX_ITERATIONS", "10")
        )

        self.temperature = float(
            os.getenv("TEMPERATURE", "0.2")
        )

        self.system_prompt = (
            os.getenv("AGENT_SYSTEM_PROMPT", "").strip()
            or os.getenv("AGENT_SYSTEM_PROMPT_CHABOT", "").strip()
            or None
        )

        self.workspace = Workspace()
        self.tools = Tools(self.workspace)

        self.agent = AgentCore(
            model=self.model,
            base_url=self.base_url,
            tools=self.tools,
            max_iterations=self.max_iterations,
            temperature=self.temperature,
            system_prompt=self.system_prompt
        )

        self.busy = False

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
                    f"Model: {self.model}",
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

                yield RichLog(
                    id="chat-log",
                    wrap=True,
                    markup=False,
                    highlight=False,
                    auto_scroll=True
                )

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
    # LOGGING
    # ========================================================

    def write_log(self, author, message, style="white"):

        log = self.query_one("#chat-log", RichLog)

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

    def set_status(self, message, color="green"):

        status = self.query_one("#status", Static)

        status.update(
            Text(f"● {message}", style=color)
        )

    # ========================================================
    # FILE EXPLORER
    # ========================================================

    def refresh_file_list(self):

        root = Path(self.workspace.root)

        ignored = {
            ".git",
            ".venv",
            "venv",
            "__pycache__",
            "node_modules"
        }

        files = []

        try:

            for path in root.rglob("*"):

                if any(part in ignored for part in path.parts):
                    continue

                if path.is_file():

                    relative = path.relative_to(root)

                    files.append(
                        ("📄 " if path.is_file() else "📁 ")
                        + str(relative)
                    )

                if len(files) >= 50:
                    break

            if not files:
                result = "Nenhum arquivo encontrado."

            else:
                result = "\n".join(files)

        except Exception as error:  # noqa: BLE001 - handler de UI: exibe erro inesperado ao usuário
            result = f"Erro ao listar arquivos: {error}"

        self.query_one("#file-list", Static).update(result)

    # ========================================================
    # INPUT HANDLER
    # ========================================================

    async def on_input_submitted(self, event):

        prompt = event.value.strip()

        event.input.value = ""

        if not prompt:
            return

        command = prompt.lower()

        # EXIT

        if command in ("/exit", "/quit", "exit"):

            self.exit()
            return

        # CLEAR

        if command == "/clear":

            self.action_clear_chat()
            return

        # HELP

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

        # FILES

        if command == "/files":

            self.refresh_file_list()

            self.write_log(
                "SYSTEM",
                "Lista de arquivos atualizada.",
                "green"
            )

            return

        # REFRESH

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

        self.set_status(
            "TORX IS THINKING...",
            "yellow"
        )

        self.query_one("#prompt", Input).disabled = True

        try:

            # Executa o agente fora da thread da interface.
            response = await asyncio.to_thread(
                self.agent.chat,
                prompt
            )

            self.write_log(
                "TORX",
                response,
                "bold white"
            )

            self.refresh_file_list()

            self.set_status(
                "TASK COMPLETED",
                "green"
            )

        except Exception as error:  # noqa: BLE001 - handler de UI: exibe erro inesperado ao usuário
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

            input_widget = self.query_one(
                "#prompt",
                Input
            )

            input_widget.disabled = False
            input_widget.focus()

    # ========================================================
    # ACTIONS
    # ========================================================

    def action_clear_chat(self):

        self.agent.messages = self.agent.messages[:1]

        self.query_one("#chat-log", RichLog).clear()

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

    app = TorxApp()
    app.run()


if __name__ == "__main__":
    main()
