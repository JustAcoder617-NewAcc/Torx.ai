import asyncio

import pytest
import requests

from Torx_Chat import torx_chat
from Torx_Chat.torx_chat import TorxChatApp, normalize_model_name


def set_chat_env(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("LLM_MODEL", "qwen2.5:3b")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
    monkeypatch.setenv("CHATBOT_NAME", "Torx")
    monkeypatch.delenv("AGENT_SYSTEM_PROMPT_CHATBOT", raising=False)
    monkeypatch.setenv("AGENT_SYSTEM_PROMPT_CHABOT", "prompt")
    monkeypatch.setenv("TEMPERATURE", "0.7")
    monkeypatch.setenv("MAX_TOKENS", "128")


@pytest.fixture
def chat_app(monkeypatch):
    set_chat_env(monkeypatch)
    return TorxChatApp()


def test_normalize_model_name_distinguishes_tags():
    assert normalize_model_name("Torx.ai") == "Torx.ai:latest"
    assert normalize_model_name("Torx.ai:latest") == "Torx.ai:latest"
    assert normalize_model_name("qwen2.5:3b") != normalize_model_name(
        "qwen2.5:7b"
    )
    assert normalize_model_name("localhost:5000/model") == (
        "localhost:5000/model:latest"
    )


def test_invalid_temperature_raises_friendly_error(monkeypatch):
    set_chat_env(monkeypatch)
    monkeypatch.setenv("TEMPERATURE", "abc")

    with pytest.raises(ValueError, match="TEMPERATURE"):
        TorxChatApp()


def test_request_chat_surfaces_stream_error_and_rolls_back(chat_app, monkeypatch):
    class FakeResponse:
        def __init__(self):
            self.closed = False

        def raise_for_status(self):
            return None

        def iter_lines(self):
            return [b'{"error": "modelo nao encontrado"}']

        def close(self):
            self.closed = True

    fake_response = FakeResponse()
    monkeypatch.setattr(
        torx_chat.requests,
        "post",
        lambda *args, **kwargs: fake_response,
    )

    with pytest.raises(RuntimeError, match="modelo nao encontrado"):
        asyncio.run(chat_app._request_chat("oi"))

    assert fake_response.closed
    assert chat_app.messages == []


def test_check_ollama_warns_on_model_tag_mismatch(chat_app, monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"models": [{"name": "qwen2.5:7b"}]}

    monkeypatch.setattr(
        torx_chat.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(),
    )
    logs = []
    statuses = []
    monkeypatch.setattr(
        chat_app,
        "write_log",
        lambda author, message, style="white": logs.append((author, message)),
    )
    monkeypatch.setattr(
        chat_app,
        "set_status",
        lambda message, color="green": statuses.append((message, color)),
    )

    asyncio.run(chat_app.check_ollama())

    assert any("não encontrado" in message for _, message in logs)
    assert ("CONNECTED", "#4ade80") in statuses


def test_check_ollama_reports_invalid_json(chat_app, monkeypatch):
    response = requests.Response()
    response.status_code = 200
    response._content = b"not-json"

    monkeypatch.setattr(
        torx_chat.requests,
        "get",
        lambda *args, **kwargs: response,
    )
    logs = []
    statuses = []
    monkeypatch.setattr(
        chat_app,
        "write_log",
        lambda author, message, style="white": logs.append((author, message)),
    )
    monkeypatch.setattr(
        chat_app,
        "set_status",
        lambda message, color="green": statuses.append((message, color)),
    )

    asyncio.run(chat_app.check_ollama())

    assert ("INVALID RESPONSE", "#ef4444") in statuses
    assert any("Resposta inválida" in message for _, message in logs)
    assert ("OLLAMA OFFLINE", "#ef4444") not in statuses


def test_reset_chat_is_blocked_while_busy(chat_app, monkeypatch):
    chat_app.busy = True
    chat_app.messages.append({"role": "user", "content": "oi"})
    logs = []
    monkeypatch.setattr(
        chat_app,
        "write_log",
        lambda author, message, style="white": logs.append((author, message)),
    )

    chat_app.action_reset_chat()

    assert len(chat_app.messages) == 1
    assert any("Aguarde" in message for _, message in logs)


def test_missing_system_prompt_error_names_documented_variable(monkeypatch):
    set_chat_env(monkeypatch)
    monkeypatch.delenv("AGENT_SYSTEM_PROMPT_CHATBOT", raising=False)
    monkeypatch.delenv("AGENT_SYSTEM_PROMPT_CHABOT", raising=False)

    with pytest.raises(ValueError, match="AGENT_SYSTEM_PROMPT_CHATBOT"):
        TorxChatApp()


# ---------------------------------------------------------------------------
# Orçamento de contexto (CHAT_MAX_CONTEXT_CHARS)
# ---------------------------------------------------------------------------

def test_chat_context_budget_default_and_override(monkeypatch):
    set_chat_env(monkeypatch)
    monkeypatch.delenv("CHAT_MAX_CONTEXT_CHARS", raising=False)

    assert TorxChatApp().max_context_chars == TorxChatApp.MAX_CONTEXT_CHARS

    monkeypatch.setenv("CHAT_MAX_CONTEXT_CHARS", "900")
    assert TorxChatApp().max_context_chars == 900

    monkeypatch.setenv("CHAT_MAX_CONTEXT_CHARS", "0")
    with pytest.raises(ValueError, match="CHAT_MAX_CONTEXT_CHARS"):
        TorxChatApp()

    monkeypatch.setenv("CHAT_MAX_CONTEXT_CHARS", "muitos")
    with pytest.raises(ValueError, match="CHAT_MAX_CONTEXT_CHARS"):
        TorxChatApp()


def test_trim_history_keeps_the_recent_messages(chat_app):
    chat_app.messages = [
        {"role": "user", "content": "a" * 100},
        {"role": "assistant", "content": "b" * 100},
        {"role": "user", "content": "c" * 100},
        {"role": "assistant", "content": "d" * 100},
    ]
    # Espaço para um único par recente além do system prompt.
    chat_app.max_context_chars = len(chat_app.system_prompt) + 250

    dropped = chat_app.trim_history()

    assert dropped == 2
    assert [message["content"][0] for message in chat_app.messages] == ["c", "d"]
    assert chat_app.history_size() <= chat_app.max_context_chars


def test_trim_history_never_removes_the_last_two_messages(chat_app):
    chat_app.messages = [
        {"role": "user", "content": "x" * 5000},
        {"role": "assistant", "content": "y" * 5000},
    ]
    chat_app.max_context_chars = 1

    assert chat_app.trim_history() == 0
    assert len(chat_app.messages) == 2


def test_request_chat_trims_the_history_before_sending(chat_app, monkeypatch):
    chat_app.max_context_chars = len(chat_app.system_prompt) + 300
    chat_app.messages = [
        {"role": "user", "content": "antigo " * 100},
        {"role": "assistant", "content": "resposta " * 100},
    ]

    class FakeResponse:
        def raise_for_status(self):
            return None

        def iter_lines(self):
            return [
                b'{"message": {"content": "ok"}, "done": true}',
            ]

        def close(self):
            return None

    sent = {}

    def fake_post(_url, json=None, **kwargs):
        sent["messages"] = json["messages"]
        return FakeResponse()

    monkeypatch.setattr(torx_chat.requests, "post", fake_post)

    answer = asyncio.run(chat_app._request_chat("nova pergunta"))

    assert answer == "ok"
    assert sent["messages"][0]["role"] == "system"
    assert [message["role"] for message in sent["messages"][1:]] == ["user"]
    assert sent["messages"][1]["content"] == "nova pergunta"
    assert all(
        "antigo" not in str(message.get("content", ""))
        for message in sent["messages"]
    )


def test_request_chat_rejects_a_stream_that_ends_without_done(chat_app, monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def iter_lines(self):
            return [b'{"message": {"content": "resposta parcial"}, "done": false}']

        def close(self):
            return None

    monkeypatch.setattr(
        torx_chat.requests,
        "post",
        lambda *args, **kwargs: FakeResponse(),
    )

    with pytest.raises(RuntimeError, match="interrompida"):
        asyncio.run(chat_app._request_chat("oi"))

    # O turno incompleto não pode virar histórico da conversa.
    assert chat_app.messages == []


def test_request_chat_reports_a_corrupt_stream(chat_app, monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def iter_lines(self):
            return [b'{"message": {"content": "parcial"}, "done": fal']

        def close(self):
            return None

    monkeypatch.setattr(
        torx_chat.requests,
        "post",
        lambda *args, **kwargs: FakeResponse(),
    )

    with pytest.raises(RuntimeError, match="interrompida"):
        asyncio.run(chat_app._request_chat("oi"))

    assert chat_app.messages == []


def test_request_chat_closes_the_stream_on_http_error(chat_app, monkeypatch):
    class FakeResponse:
        def __init__(self):
            self.closed = False

        def raise_for_status(self):
            raise requests.exceptions.HTTPError("404 Client Error")

        def iter_lines(self):
            return []

        def close(self):
            self.closed = True

    fake_response = FakeResponse()
    monkeypatch.setattr(
        torx_chat.requests,
        "post",
        lambda *args, **kwargs: fake_response,
    )

    with pytest.raises(requests.exceptions.HTTPError):
        asyncio.run(chat_app._request_chat("oi"))

    # Sem close() a conexão do stream fica presa no pool a cada erro HTTP.
    assert fake_response.closed

