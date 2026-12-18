import os
from pathlib import Path

import requests
from dotenv import load_dotenv
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header, Input, RichLog, Static


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(ENV_PATH)


class TorxChatApp(App):
    TITLE = "Torx AI"
    SUB_TITLE = "Chatbot Local"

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

    BINDINGS = [
        ("ctrl+c", "quit", "Sair"),
        ("ctrl+l", "clear_chat", "Limpar"),
        ("ctrl+r", "reset_chat", "Resetar"),
    ]

    def __init__(self):
        super().__init__()

        self.provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
        self.model = os.getenv("LLM_MODEL", "qwen2.5:1.5b").strip()
        self.base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip().rstrip("/")
        self.agent_name = "Torx Ai"
        self.temperature = float(os.getenv("TEMPERATURE", "0.7"))
        self.max_tokens = int(os.getenv("MAX_TOKENS", "2048"))

        if self.provider != "ollama":
            raise RuntimeError(f"Provedor não suportado: {self.provider}")

        self.messages = []
        self.busy = False
        self.reset_messages()

    def reset_messages(self):
        self.messages = []

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="main-container"):
            with Vertical(id="sidebar"):
                yield Static("◆ TORX AI", id="brand")
                yield Static("MODELO", classes="section-title")
                yield Static(self.model, classes="info", id="model-info")
                yield Static("COMANDOS", classes="section-title")
                yield Static(
                    "/help   mostrar ajuda\n"
                    "/clear  limpar tela\n"
                    "/reset  resetar conversa\n"
                    "/model  mostrar modelo\n"
                    "/exit   sair",
                    classes="info",
                )

            with Vertical(id="chat-panel"):
                yield Static("CHAT", id="chat-title")
                yield RichLog(id="chat-log", wrap=True, markup=False, highlight=False, auto_scroll=True)
                yield Static("● READY", id="status")
                yield Input(placeholder="Fale com o Torx Ai...", id="prompt")
        yield Footer()

    def on_mount(self):
        self.write_log("SYSTEM", "Torx Ai inicializado.", "bold green")
        self.write_log("SYSTEM", f"Modelo: {self.model}", "cyan")
        self.write_log("TORX AI", "Olá! Como posso ajudar?", "bold white")
        self.query_one("#prompt", Input).focus()

    def write_log(self, author, message, style="white"):
        log = self.query_one("#chat-log", RichLog)
        log.write(Text(f"\n{author} > ", style="bold " + style))
        log.write(Text(str(message), style=style))

    def set_status(self, message, color="green"):
        status = self.query_one("#status", Static)
        status.update(Text(f"● {message}", style=color))

    def action_clear_chat(self):
        self.query_one("#chat-log", RichLog).clear()
        self.set_status("READY")

    def action_reset_chat(self):
        self.reset_messages()
        self.query_one("#chat-log", RichLog).clear()
        self.write_log("SYSTEM", "Conversa resetada.", "yellow")
        self.set_status("READY")

    async def on_input_submitted(self, event: Input.Submitted):
        prompt = event.value.strip()
        event.input.value = ""

        if not prompt:
            return

        cmd = prompt.lower()
        if cmd in ("/exit", "/quit", "exit", "quit"):
            self.exit()
            return
        if cmd == "/clear":
            self.action_clear_chat()
            return
        if cmd == "/reset":
            self.action_reset_chat()
            return
        if cmd == "/help":
            self.write_log(
                "HELP",
                "/help   mostrar ajuda\n"
                "/clear  limpar tela\n"
                "/reset  resetar conversa\n"
                "/model  mostrar modelo\n"
                "/exit   sair\n"
                "Ctrl+L  limpar tela\n"
                "Ctrl+R  resetar conversa",
                "cyan",
            )
            return
        if cmd == "/model":
            self.write_log("SYSTEM", f"Modelo: {self.model}", "cyan")
            return

        if self.busy:
            self.write_log("SYSTEM", "Aguarde a resposta atual terminar.", "yellow")
            return

        self.write_log("YOU", prompt, "bold cyan")
        self.busy = True
        self.set_status("THINKING...", "#f59e0b")
        self.run_worker(self.ask_model(prompt), exclusive=True, thread=False)

    async def ask_model(self, prompt: str):
        try:
            answer = await self._request_chat(prompt)
            self.write_log(self.agent_name.upper(), answer, "white")
            self.set_status("READY", "#4ade80")
        except requests.exceptions.ConnectionError:
            self.write_log(
                "ERROR",
                f"Não foi possível conectar ao Ollama em {self.base_url}. Verifique se o Ollama está rodando.",
                "bold red",
            )
            self.set_status("CONNECTION ERROR", "#ef4444")
        except requests.exceptions.Timeout:
            self.write_log("ERROR", "Tempo limite excedido ao aguardar resposta do modelo.", "bold red")
            self.set_status("TIMEOUT", "#ef4444")
        except Exception as error:
            self.write_log("ERROR", str(error), "bold red")
            self.set_status("ERROR", "#ef4444")
        finally:
            self.busy = False
            self.query_one("#prompt", Input).focus()

    async def _request_chat(self, prompt: str) -> str:
        import asyncio

        self.messages.append({"role": "user", "content": prompt})

        def call():
            response = requests.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": self.messages,
                    "stream": False,
                    "options": {
                        "temperature": self.temperature,
                        "num_predict": self.max_tokens,
                    },
                },
                timeout=180,
            )
            response.raise_for_status()
            data = response.json()
            message = data.get("message", {})
            return (message.get("content") or "").strip()

        answer = await asyncio.to_thread(call)
        if not answer:
            answer = "(sem resposta)"
        self.messages.append({"role": "assistant", "content": answer})
        return answer


if __name__ == "__main__":
    TorxChatApp().run()
