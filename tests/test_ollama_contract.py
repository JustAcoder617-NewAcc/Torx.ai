"""Contrato HTTP entre as aplicações e o Ollama, exercitado sobre sockets reais.

Os testes de unidade (`tests/test_agent_core.py`, `tests/test_chat.py`) trocam
`requests` por objetos falsos. Aqui o `requests` real abre uma conexão com um
servidor HTTP local que reproduz os endpoints documentados do Ollama
(`GET /api/tags` e `POST /api/chat`), de modo que o wire format também é
verificado: streaming NDJSON, `tool_calls` com argumentos em JSON, status HTTP
transitórios e definitivos.

Nenhum modelo é baixado e o Ollama não precisa estar instalado.
"""

import asyncio
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import requests
from conftest import make_config

from Torx_Chat.torx_chat import TorxChatApp
from Torx_Coder.core import AgentCore
from Torx_Coder.tools import Tools
from Torx_Coder.workspace import Workspace

CONFIG_VARS = [
    "LLM_PROVIDER",
    "LLM_MODEL",
    "AGENT_MODEL",
    "AGENT_NAME",
    "OLLAMA_BASE_URL",
    "CHATBOT_NAME",
    "AGENT_SYSTEM_PROMPT_CHATBOT",
    "AGENT_SYSTEM_PROMPT_CHABOT",
    "TEMPERATURE",
    "MAX_TOKENS",
    "MAX_ITERATIONS",
    "OLLAMA_NUM_CTX",
    "OLLAMA_NUM_PREDICT",
    "CHAT_NUM_CTX",
    "CHAT_MAX_CONTEXT_CHARS",
    "CHAT_MAX_RETRIES",
    "CHAT_RETRY_BACKOFF",
]


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/api/tags":
            self.send_error(404)
            return

        self.server.recorded.append({"method": "GET", "path": self.path})
        body = json.dumps(self.server.tags).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        self.server.recorded.append(
            {"method": "POST", "path": self.path, "payload": payload}
        )

        scripted = self.server.replies.pop(0) if self.server.replies else {
            "message": {"role": "assistant", "content": "sem script"}
        }

        status = scripted.get("status", 200)

        if status != 200:
            body = scripted.get("body", "").encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if "chunks" in scripted:
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Connection", "close")
            self.end_headers()

            for chunk in scripted["chunks"]:
                self.wfile.write((json.dumps(chunk) + "\n").encode("utf-8"))
                self.wfile.flush()

            self.close_connection = True
            return

        body = json.dumps(scripted).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class StubOllama:
    """Servidor HTTP local que imita os endpoints usados pelas aplicações."""

    def __init__(self, replies=None, tags=None):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.server.replies = list(replies or [])
        self.server.recorded = []
        self.server.tags = tags if tags is not None else {"models": []}
        self._thread = threading.Thread(
            target=self.server.serve_forever, daemon=True
        )

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *_exc_info):
        self.server.shutdown()
        self.server.server_close()

    @property
    def base_url(self):
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    @property
    def recorded(self):
        return self.server.recorded

    def chat_requests(self):
        return [item for item in self.recorded if item["method"] == "POST"]


def _closed_port_url():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}"


def _chat_app(monkeypatch, base_url, **overrides):
    for name in CONFIG_VARS:
        monkeypatch.delenv(name, raising=False)

    env = {
        "LLM_PROVIDER": "ollama",
        "LLM_MODEL": "qwen2.5:3b",
        "OLLAMA_BASE_URL": base_url,
        "CHATBOT_NAME": "Torx",
        "AGENT_SYSTEM_PROMPT_CHATBOT": "Você é o Torx.",
        "TEMPERATURE": "0.7",
        "MAX_TOKENS": "512",
    }
    env.update(overrides)

    for key, value in env.items():
        monkeypatch.setenv(key, value)

    return TorxChatApp()


def _captured(app, monkeypatch):
    logs = []
    statuses = []
    monkeypatch.setattr(
        app,
        "write_log",
        lambda author, message, style="white": logs.append((author, message)),
    )
    monkeypatch.setattr(
        app,
        "set_status",
        lambda message, color="green": statuses.append((message, color)),
    )
    return logs, statuses


def _agent(tmp_path, base_url, **kwargs):
    workspace = Workspace(tmp_path)
    overrides = {
        key: kwargs.pop(key)
        for key in ("max_iterations", "temperature", "num_ctx", "num_predict")
        if key in kwargs
    }
    return AgentCore(
        tools=Tools(workspace),
        config=make_config(base_url=base_url, model="qwen2.5-coder:3b", **overrides),
        **kwargs,
    )


# ---------------------------------------------------------------------------
# Torx-Chat <-> Ollama
# ---------------------------------------------------------------------------

def test_chat_streams_the_answer_over_http(monkeypatch):
    chunks = [
        {"message": {"role": "assistant", "content": "Olá"}, "done": False},
        {"message": {"role": "assistant", "content": ", mundo"}, "done": False},
        {"message": {"role": "assistant", "content": ""}, "done": True},
    ]

    with StubOllama(replies=[{"chunks": chunks}]) as stub:
        app = _chat_app(monkeypatch, stub.base_url)
        answer = asyncio.run(app._request_chat("oi"))

        requests = stub.chat_requests()
        assert len(requests) == 1
        assert requests[0]["path"] == "/api/chat"

        payload = requests[0]["payload"]
        assert payload["model"] == "qwen2.5:3b"
        assert payload["stream"] is True
        assert payload["options"] == {
            "temperature": 0.7,
            "num_predict": 512,
            "num_ctx": TorxChatApp.NUM_CTX,
        }
        assert payload["messages"][0] == {
            "role": "system",
            "content": "Você é o Torx.",
        }
        assert payload["messages"][1] == {"role": "user", "content": "oi"}

    assert answer == "Olá, mundo"
    assert app.messages == [
        {"role": "user", "content": "oi"},
        {"role": "assistant", "content": "Olá, mundo"},
    ]


def test_chat_reports_the_model_installed_on_the_server(monkeypatch):
    tags = {"models": [{"name": "qwen2.5:3b"}, {"name": "qwen2.5-coder:3b"}]}

    with StubOllama(tags=tags) as stub:
        app = _chat_app(monkeypatch, stub.base_url)
        logs, statuses = _captured(app, monkeypatch)

        asyncio.run(app.check_ollama())

    assert ("CONNECTED", "#4ade80") in statuses
    assert not any("não encontrado" in message for _, message in logs)


def test_chat_warns_when_the_model_tag_is_missing_on_the_server(monkeypatch):
    with StubOllama(tags={"models": [{"name": "qwen2.5:7b"}]}) as stub:
        app = _chat_app(monkeypatch, stub.base_url)
        logs, _ = _captured(app, monkeypatch)

        asyncio.run(app.check_ollama())

    assert any("não encontrado" in message for _, message in logs)


def test_chat_reports_an_offline_server(monkeypatch):
    app = _chat_app(monkeypatch, _closed_port_url())
    logs, statuses = _captured(app, monkeypatch)

    asyncio.run(app.check_ollama())

    assert ("OLLAMA OFFLINE", "#ef4444") in statuses
    assert any("Não foi possível conectar" in message for _, message in logs)


def test_chat_rolls_back_the_turn_when_ollama_answers_with_an_error(monkeypatch):
    error_line = {"error": "model 'qwen2.5:3b' not found", "done": True}

    with StubOllama(replies=[{"chunks": [error_line]}]) as stub:
        app = _chat_app(monkeypatch, stub.base_url)

        with pytest.raises(RuntimeError, match="not found"):
            asyncio.run(app._request_chat("oi"))

    assert app.messages == []


# ---------------------------------------------------------------------------
# Torx-Code <-> Ollama
# ---------------------------------------------------------------------------

def test_coder_runs_the_tool_loop_over_http(tmp_path, monkeypatch):
    for name in CONFIG_VARS:
        monkeypatch.delenv(name, raising=False)

    replies = [
        {
            "message": {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "function": {
                            "name": "write_file",
                            "arguments": json.dumps(
                                {"path": "hello.txt", "content": "olá\n"}
                            ),
                        }
                    }
                ],
            }
        },
        {"message": {"role": "assistant", "content": "Arquivo criado."}},
    ]

    with StubOllama(replies=replies) as stub:
        agent = _agent(tmp_path, stub.base_url, max_iterations=4)
        answer = agent.chat("crie hello.txt")
        requests = stub.chat_requests()

    assert answer == "Arquivo criado."
    assert (tmp_path / "hello.txt").read_text(encoding="utf-8") == "olá\n"

    assert len(requests) == 2
    first_payload = requests[0]["payload"]
    assert first_payload["stream"] is True
    assert first_payload["model"] == agent.model
    assert first_payload["options"] == {
        "temperature": 0.2,
        "num_ctx": agent.num_ctx,
        "num_predict": agent.num_predict,
    }
    assert len(first_payload["tools"]) == len(agent.tool_definitions)

    second_messages = requests[1]["payload"]["messages"]
    tool_messages = [m for m in second_messages if m.get("role") == "tool"]
    assert tool_messages == [
        {
            "role": "tool",
            "tool_name": "write_file",
            "content": "Arquivo salvo: hello.txt",
        }
    ]


def test_coder_retries_a_transient_server_error(tmp_path, monkeypatch):
    for name in CONFIG_VARS:
        monkeypatch.delenv(name, raising=False)

    replies = [
        {"status": 503, "body": "modelo carregando"},
        {"message": {"role": "assistant", "content": "Pronto."}},
    ]

    with StubOllama(replies=replies) as stub:
        agent = _agent(
            tmp_path, stub.base_url, max_iterations=2, retry_backoff=0
        )
        answer = agent.chat("oi")
        requests = stub.chat_requests()

    assert answer == "Pronto."
    assert len(requests) == 2
    assert agent.model_request_retries == 1


def test_coder_does_not_retry_a_missing_model(tmp_path, monkeypatch):
    for name in CONFIG_VARS:
        monkeypatch.delenv(name, raising=False)

    replies = [{"status": 404, "body": '{"error":"model not found"}'}]

    with StubOllama(replies=replies) as stub:
        agent = _agent(tmp_path, stub.base_url, max_iterations=2, retry_backoff=0)

        with pytest.raises(RuntimeError, match="404"):
            agent.chat("oi")

        requests = stub.chat_requests()

    assert len(requests) == 1
    assert agent.model_request_retries == 0


def test_coder_reports_an_offline_server(tmp_path, monkeypatch):
    for name in CONFIG_VARS:
        monkeypatch.delenv(name, raising=False)

    agent = _agent(
        tmp_path,
        _closed_port_url(),
        max_iterations=2,
        max_retries=0,
        retry_backoff=0,
    )

    with pytest.raises(RuntimeError, match="Falha ao conectar"):
        agent.chat("oi")


def test_chat_retries_a_transient_server_error(monkeypatch):
    replies = [
        {"status": 503, "body": "modelo carregando"},
        {
            "chunks": [
                {"message": {"role": "assistant", "content": "Pronto."}, "done": True}
            ]
        },
    ]

    with StubOllama(replies=replies) as stub:
        app = _chat_app(
            monkeypatch, stub.base_url, CHAT_RETRY_BACKOFF="0"
        )
        answer = asyncio.run(app._request_chat("oi"))
        requests_made = stub.chat_requests()

    assert answer == "Pronto."
    assert len(requests_made) == 2
    assert app.model_request_retries == 1
    assert app.messages == [
        {"role": "user", "content": "oi"},
        {"role": "assistant", "content": "Pronto."},
    ]


def test_chat_does_not_retry_a_missing_model(monkeypatch):
    replies = [{"status": 404, "body": '{"error":"model not found"}'}]

    with StubOllama(replies=replies) as stub:
        app = _chat_app(monkeypatch, stub.base_url, CHAT_RETRY_BACKOFF="0")

        with pytest.raises(requests.exceptions.HTTPError):
            asyncio.run(app._request_chat("oi"))

        requests_made = stub.chat_requests()

    assert len(requests_made) == 1
    assert app.model_request_retries == 0
    assert app.messages == []
