#!/usr/bin/env python3
import asyncio
import difflib
import hashlib
import os
import sys
import threading
from pathlib import Path
from typing import ClassVar

from dotenv import load_dotenv
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header, Input, RichLog, Static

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
    return os.getenv(name, default).strip()


def get_int_env(name, default):
    raw = get_env(name, str(default))

    try:
        return int(raw)
    except ValueError as error:
        raise ValueError(
            f"{name} deve ser um número inteiro válido."
        ) from error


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
    /* ========================================
       SCREEN & BASE
       ======================================== */
    Screen {
        background: #0b0f19;
        color: #e2e8f0;
    }

    /* ========================================
       HEADER
       ======================================== */
    Header {
        background: #111827;
        color: #4ade80;
        border-bottom: solid #263449;
    }

    Header .title {
        color: #4ade80;
    }

    /* ========================================
       FOOTER
       ======================================== */
    Footer {
        background: #111827;
        border-top: solid #263449;
    }

    Footer .content {
        color: #f1f5f9;
    }

    /* ========================================
       MAIN CONTAINER
       ======================================== */
    #main-container {
        height: 1fr;
        background: #0b0f19;
    }

    /* ========================================
       SIDEBAR
       ======================================== */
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

    /* Section titles */
    .section-title {
        color: #60a5fa;
        text-style: bold;
        margin-top: 1;
        margin-bottom: 1;
    }

    /* Info lines */
    .info {
        color: #94a3b8;
        margin-bottom: 1;
    }

    /* File list */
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

    /* ========================================
       CHAT PANEL
       ======================================== */
    #chat-panel {
        width: 1fr;
        background: #0b0f19;
        padding: 2 3;
    }

    #chat-title {
        color: #4ade80;
        text-style: bold;
        margin-bottom: 1;
    }

    /* ========================================
       CHAT LOG
       ======================================== */
    #chat-log {
        height: 1fr;
        background: #1a2232;
        border: solid #263449;
        padding: 1 2;
        overflow-y: auto;
    }

    #chat-log RichLog .user-message {
        color: #4ade80;
        text-style: bold;
    }

    #chat-log RichLog .assistant-message {
        color: #cbd5e1;
    }

    #chat-log RichLog .system-message {
        color: #94a3b8;
        text-style: italic;
    }

    /* ========================================
       STATUS BAR
       ======================================== */
    #status {
        height: 1;
        color: #4ade80;
        margin-top: 1;
        padding: 0 1;
    }

    #status .--good {
        color: #4ade80;
    }

    #status .--warning {
        color: #f6e05e;
    }

    #status .--error {
        color: #f87171;
    }

    /* ========================================
       INPUT PROMPT
       ======================================== */
    #prompt {
        border: solid #60a5fa;
        background: #111827;
        color: #f1f5f9;
    }

    #prompt:focus {
        border: solid #4ade80;
        background: #1a2232;
    }

    #prompt:focus Input {
        background: #1a2232;
        color: #cbd5e1;
    }

    #prompt Input.-placeholder {
        color: #94a3b8;
    }

    #prompt:disabled {
        opacity: 0.5;
    }

    /* ========================================
       TRANSITIONS
       ======================================== */
    Static,
    Input {
        transition: background 150ms out_cubic, border 150ms out_cubic, color 150ms out_cubic;
    }
    """

    MAX_FILE_LIST_ENTRIES = 50

    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [  # type: ignore[assignment]
        ("ctrl+c", "quit", "Sair"),
        ("ctrl+l", "clear_chat", "Limpar"),
        ("ctrl+r", "refresh_files", "Atualizar arquivos"),
    ]

    def __init__(self):
        super().__init__()

        self.provider = get_env("LLM_PROVIDER", "ollama").lower()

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

        self.max_iterations = get_int_env("MAX_ITERATIONS", 10)
        self.temperature = get_float_env("TEMPERATURE", 0.2)

        if self.max_iterations <= 0:
            raise ValueError("MAX_ITERATIONS deve ser positivo.")

        if not 0 <= self.temperature <= 2:
            raise ValueError(
                "TEMPERATURE deve estar entre 0 e 2."
            )

        self.system_prompt = get_env("AGENT_SYSTEM_PROMPT") or None

        self.workspace = Workspace()
        self.tools = Tools(self.workspace)

        self.agent = AgentCore(
            model=self.model,
            base_url=self.base_url,
            tools=self.tools,
            max_iterations=self.max_iterations,
            temperature=self.temperature,
            system_prompt=self.system_prompt,
            on_event=self.on_agent_event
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
                    f"Model: {self.model}",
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
                f"\n{sanitize_text(author)} > ",
                style="bold " + style
            )
        )

        log.write(
            Text(
                sanitize_text(message),
                style=style
            )
        )

    def set_status(self, message, color="green"):

        status = self.query_one("#status", Static)

        status.update(
            Text(f"● {message}", style=color)
        )

    def on_agent_event(self, event: AgentEvent):

        if not self.is_running:
            return

        if threading.get_ident() == self._ui_thread_id:
            self.log_agent_event(event)
            return

        # Eventos do agente chegam de uma thread de trabalho. Executamos o log
        # de forma síncrona no loop da interface para preservar a ordem em
        # relação à resposta final.
        try:
            self.call_from_thread(self.log_agent_event, event)
        except RuntimeError:
            pass

    def log_agent_event(self, event: AgentEvent):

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

        author, style = styles.get(event.kind, ("TORX", "white"))

        self.write_log(author, event.message, style)

        if event.kind == "thinking":
            self.set_status("TORX IS THINKING...", "yellow")
        elif event.kind == "tool_start":
            self.set_status("TORX IS WORKING...", "cyan")
        elif event.kind in ("tool_end", "tool_error"):
            self.set_status("TORX IS THINKING...", "yellow")
        elif event.kind == "final":
            self.set_status("TASK COMPLETED", "green")
        elif event.kind == "warning":
            self.set_status("WARNING", "yellow")
        elif event.kind == "error":
            self.set_status("ERROR", "red")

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
        visible = [f"📄 {name}" for name in files[:limit]]
        remaining = len(files) - len(visible)

        if remaining > 0:
            visible.append(f"... e {remaining} outros arquivos")

        return "\n".join(visible)

    def refresh_file_list(self):

        self.query_one("#file-list", Static).update(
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

            if isinstance(response, str) and response.strip():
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

    def action_clear_chat(self):

        if self.busy:
            self.write_log(
                "SYSTEM",
                "Aguarde a tarefa atual terminar antes de limpar a conversa.",
                "yellow"
            )
            return

        self.agent.reset()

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
    
    def create_directory(self, path):
        target = self.resolve(path)

        target.mkdir(parents=True, exist_ok=True)

        if not target.is_dir():
            raise PermissionError("O destino não é um diretório.")

        return f"Diretório criado: {path}"

    def rename_file(self, path, new_path):
        source = self.resolve(path)
        destination = self.resolve(new_path)

        if not source.is_file():
            raise FileNotFoundError(path)

        if destination.exists():
            raise FileExistsError(new_path)

        if not destination.parent.is_dir():
            raise FileNotFoundError(
                "O diretório de destino não existe."
            )

        source.rename(destination)

        return f"Arquivo renomeado: {path} -> {new_path}"

    def copy_file(self, path, destination):
        source = self.resolve(path)
        target = self.resolve(destination)

        if not source.is_file():
            raise FileNotFoundError(path)

        if target.exists():
            raise FileExistsError(destination)

        if not target.parent.is_dir():
            raise FileNotFoundError(
                "O diretório de destino não existe."
            )

        content = self.read_text(path)

        self.write(destination, content)

        return f"Arquivo copiado: {path} -> {destination}"

    def move_file(self, path, destination):
        source = self.resolve(path)
        target = self.resolve(destination)

        if not source.is_file():
            raise FileNotFoundError(path)

        if target.exists():
            raise FileExistsError(destination)

        if not target.parent.is_dir():
            raise FileNotFoundError(
                "O diretório de destino não existe."
            )

        source.rename(target)

        return f"Arquivo movido: {path} -> {destination}"

    def read_lines(self, path, start=1, end=None):
        if (
            not isinstance(start, int)
            or isinstance(start, bool)
            or start < 1
        ):
            raise ValueError("start precisa ser um inteiro positivo.")

        if end is not None and (
            not isinstance(end, int)
            or isinstance(end, bool)
            or end < start
        ):
            raise ValueError("end inválido.")

        content = self.read_text(path)
        lines = content.splitlines()

        selected = lines[start - 1:end]

        return "\n".join(
            f"{number}: {line}"
            for number, line in enumerate(selected, start=start)
        )

    def tree_directory(self, path=".", max_depth=5):
        if (
            not isinstance(max_depth, int)
            or isinstance(max_depth, bool)
            or not 1 <= max_depth <= 20
        ):
            raise ValueError("max_depth precisa estar entre 1 e 20.")

        if path == ".":
            target = self.root
        else:
            target = self.resolve(path)

        if not target.is_dir():
            raise NotADirectoryError(path)

        excluded = {item.lower() for item in self.EXCLUDED}
        results = []
        max_entries = 1000

        def walk(directory, prefix="", depth=0):
            if depth >= max_depth or len(results) >= max_entries:
                return

            try:
                entries = sorted(
                    directory.iterdir(),
                    key=lambda item: (
                        not item.is_dir(),
                        item.name.lower()
                    )
                )
            except OSError:
                return

            entries = [
                item for item in entries
                if not item.is_symlink()
                and item.name.lower() not in excluded
                and not self.is_sensitive(item)
            ]

            for index, item in enumerate(entries):
                if len(results) >= max_entries:
                    return

                last = index == len(entries) - 1
                connector = "└── " if last else "├── "

                label = item.name + ("/" if item.is_dir() else "")
                results.append(prefix + connector + label)

                if item.is_dir():
                    extension = "    " if last else "│   "
                    walk(item, prefix + extension, depth + 1)

        results.append(target.name + "/")
        walk(target)

        if len(results) >= max_entries:
            results.append("... limite de entradas atingido.")

        return "\n".join(results)

    def get_file_info(self, path):
        target = self.resolve(path)

        if not target.is_file():
            raise FileNotFoundError(path)

        metadata = target.stat()

        return {
            "name": target.name,
            "path": str(target.relative_to(self.root)),
            "extension": target.suffix or None,
            "size_bytes": metadata.st_size,
            "modified": metadata.st_mtime,
            "created": metadata.st_ctime,
            "is_file": True,
            "is_symlink": False,
        }

    def get_file_hash(self, path):
        target = self.resolve(path)

        if not target.is_file():
            raise FileNotFoundError(path)

        if target.stat().st_size > self.MAX_READ_SIZE:
            raise ValueError("Arquivo excede o limite permitido.")

        digest = hashlib.sha256()

        with target.open("rb") as file:
            for chunk in iter(lambda: file.read(65536), b""):
                digest.update(chunk)

        return digest.hexdigest()

    def compare_files(self, path1, path2):
        content1 = self.read_text(path1)
        content2 = self.read_text(path2)

        if content1 == content2:
            return "Os arquivos são idênticos."

        differences = difflib.unified_diff(
            content1.splitlines(),
            content2.splitlines(),
            fromfile=path1,
            tofile=path2,
            lineterm=""
        )

        return "\n".join(differences)

    def count_lines(self, path):
        content = self.read_text(path)
        lines = content.splitlines()

        return {
            "file": path,
            "total_lines": len(lines),
            "non_empty_lines": sum(
                1 for line in lines if line.strip()
            ),
            "empty_lines": sum(
                1 for line in lines if not line.strip()
            ),
        }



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
