import asyncio
import json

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


# ---------------------------------------------------------------------------
# Janela de contexto (CHAT_NUM_CTX)
# ---------------------------------------------------------------------------

def test_chat_num_ctx_defaults_to_the_shipped_model_window(monkeypatch):
    set_chat_env(monkeypatch)
    monkeypatch.delenv("CHAT_NUM_CTX", raising=False)
    monkeypatch.delenv("CHAT_MAX_CONTEXT_CHARS", raising=False)

    app = TorxChatApp()

    assert app.num_ctx == TorxChatApp.NUM_CTX
    # 2048 tokens * 3 caracteres/token * 75%
    assert TorxChatApp.MAX_CONTEXT_CHARS == 4608
    assert app.max_context_chars == TorxChatApp.MAX_CONTEXT_CHARS


def test_chat_num_ctx_env_scales_the_default_context_budget(monkeypatch):
    set_chat_env(monkeypatch)
    monkeypatch.delenv("CHAT_MAX_CONTEXT_CHARS", raising=False)
    monkeypatch.setenv("CHAT_NUM_CTX", "8192")

    app = TorxChatApp()

    assert app.num_ctx == 8192
    assert app.max_context_chars == 8192 * 3 * 0.75
    assert app.max_context_chars > TorxChatApp.MAX_CONTEXT_CHARS


def test_explicit_chat_context_budget_wins_over_num_ctx(monkeypatch):
    set_chat_env(monkeypatch)
    monkeypatch.setenv("CHAT_NUM_CTX", "8192")
    monkeypatch.setenv("CHAT_MAX_CONTEXT_CHARS", "1000")

    assert TorxChatApp().max_context_chars == 1000


def test_chat_num_ctx_rejects_invalid_values(monkeypatch):
    set_chat_env(monkeypatch)

    for value in ("0", "-1", "muitos"):
        monkeypatch.setenv("CHAT_NUM_CTX", value)
        with pytest.raises(ValueError, match="CHAT_NUM_CTX"):
            TorxChatApp()


def test_chat_num_ctx_is_sent_to_the_model(monkeypatch):
    set_chat_env(monkeypatch)

    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            pass

        def iter_lines(self):
            return iter([
                json.dumps(
                    {
                        "message": {"role": "assistant", "content": "ok"},
                        "done": True,
                    }
                ).encode("utf-8")
            ])

        def close(self):
            pass

    def fake_post(_url, json=None, **kwargs):
        captured.update(json)
        return FakeResponse()

    monkeypatch.setattr(torx_chat.requests, "post", fake_post)

    asyncio.run(TorxChatApp()._request_chat("oi"))

    assert captured["options"]["num_ctx"] == TorxChatApp.NUM_CTX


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
    chat_app.retry_backoff = 0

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
    chat_app.retry_backoff = 0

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



# ---------------------------------------------------------------------------
# Retentativas de falhas temporárias (CHAT_MAX_RETRIES / CHAT_RETRY_BACKOFF)
# ---------------------------------------------------------------------------

def _ok_stream_response(text="Resposta"):
    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def iter_lines(self):
            return [
                json.dumps({"message": {"content": text}, "done": True}).encode()
            ]

        def close(self):
            return None

    return FakeResponse()


def _status_response(status):
    class FakeResponse:
        status_code = status

        def raise_for_status(self):
            raise requests.exceptions.HTTPError(
                f"{status} Client Error", response=self
            )

        def iter_lines(self):
            return []

        def close(self):
            return None

    return FakeResponse()


def test_chat_retry_settings_default_and_env_override(monkeypatch):
    set_chat_env(monkeypatch)
    monkeypatch.delenv("CHAT_MAX_RETRIES", raising=False)
    monkeypatch.delenv("CHAT_RETRY_BACKOFF", raising=False)

    app = TorxChatApp()

    assert app.max_retries == TorxChatApp.MAX_RETRIES
    assert app.retry_backoff == TorxChatApp.RETRY_BACKOFF_SECONDS

    monkeypatch.setenv("CHAT_MAX_RETRIES", "0")
    monkeypatch.setenv("CHAT_RETRY_BACKOFF", "0.25")

    app = TorxChatApp()

    assert app.max_retries == 0
    assert app.retry_backoff == 0.25


@pytest.mark.parametrize(
    ("name", "value", "match"),
    [
        ("CHAT_MAX_RETRIES", "-1", "CHAT_MAX_RETRIES"),
        ("CHAT_MAX_RETRIES", "muitos", "CHAT_MAX_RETRIES"),
        ("CHAT_RETRY_BACKOFF", "-1", "CHAT_RETRY_BACKOFF"),
        ("CHAT_RETRY_BACKOFF", "abc", "CHAT_RETRY_BACKOFF"),
    ],
)
def test_chat_retry_settings_reject_invalid_values(monkeypatch, name, value, match):
    set_chat_env(monkeypatch)
    monkeypatch.delenv("CHAT_MAX_RETRIES", raising=False)
    monkeypatch.delenv("CHAT_RETRY_BACKOFF", raising=False)
    monkeypatch.setenv(name, value)

    with pytest.raises(ValueError, match=match):
        TorxChatApp()


def test_request_chat_retries_a_transient_connection_error(chat_app, monkeypatch):
    chat_app.retry_backoff = 0
    responses = [requests.exceptions.ConnectionError("recusada"), _ok_stream_response()]

    def fake_post(*args, **kwargs):
        response = responses.pop(0)

        if isinstance(response, Exception):
            raise response

        return response

    monkeypatch.setattr(torx_chat.requests, "post", fake_post)

    answer = asyncio.run(chat_app._request_chat("oi"))

    assert answer == "Resposta"
    assert chat_app.model_request_retries == 1
    assert responses == []
    assert chat_app.messages == [
        {"role": "user", "content": "oi"},
        {"role": "assistant", "content": "Resposta"},
    ]


def test_request_chat_retries_a_retryable_http_status(chat_app, monkeypatch):
    chat_app.retry_backoff = 0
    responses = [_status_response(503), _ok_stream_response("Depois do 503")]

    monkeypatch.setattr(
        torx_chat.requests,
        "post",
        lambda *args, **kwargs: responses.pop(0),
    )

    answer = asyncio.run(chat_app._request_chat("oi"))

    assert answer == "Depois do 503"
    assert chat_app.model_request_retries == 1


def test_request_chat_does_not_retry_a_permanent_http_error(chat_app, monkeypatch):
    chat_app.retry_backoff = 0
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        return _status_response(404)

    monkeypatch.setattr(torx_chat.requests, "post", fake_post)

    with pytest.raises(requests.exceptions.HTTPError):
        asyncio.run(chat_app._request_chat("oi"))

    assert len(calls) == 1
    assert chat_app.model_request_retries == 0
    assert chat_app.messages == []


def test_request_chat_retries_a_truncated_stream(chat_app, monkeypatch):
    chat_app.retry_backoff = 0

    class TruncatedResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def iter_lines(self):
            return [b'{"message": {"content": "parcial"}, "done": false}']

        def close(self):
            return None

    responses = [TruncatedResponse(), _ok_stream_response("Completa")]
    monkeypatch.setattr(
        torx_chat.requests,
        "post",
        lambda *args, **kwargs: responses.pop(0),
    )

    assert asyncio.run(chat_app._request_chat("oi")) == "Completa"
    assert chat_app.model_request_retries == 1


def test_request_chat_gives_up_after_the_last_retry(chat_app, monkeypatch):
    chat_app.max_retries = 2
    chat_app.retry_backoff = 0
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        return _status_response(500)

    monkeypatch.setattr(torx_chat.requests, "post", fake_post)

    with pytest.raises(requests.exceptions.HTTPError):
        asyncio.run(chat_app._request_chat("oi"))

    assert len(calls) == 3
    assert chat_app.model_request_retries == 2
    # O turno que falhou não pode ficar no histórico da conversa.
    assert chat_app.messages == []


def test_request_chat_backoff_grows_between_attempts(chat_app, monkeypatch):
    chat_app.max_retries = 2
    chat_app.retry_backoff = 0.5
    delays = []

    async def fake_sleep(delay):
        delays.append(delay)

    monkeypatch.setattr(torx_chat.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(
        torx_chat.requests,
        "post",
        lambda *args, **kwargs: _status_response(429),
    )

    with pytest.raises(requests.exceptions.HTTPError):
        asyncio.run(chat_app._request_chat("oi"))

    assert delays == [0.5, 1.0]


def test_transient_errors_are_classified():
    assert TorxChatApp._is_transient(requests.exceptions.ConnectionError("x"))
    assert TorxChatApp._is_transient(requests.exceptions.Timeout("x"))
    assert TorxChatApp._is_transient(requests.exceptions.ChunkedEncodingError("x"))
    assert TorxChatApp._is_transient(torx_chat._TransientChatError("stream cortado"))
    assert TorxChatApp._is_transient(_http_error_with_status(503))
    assert not TorxChatApp._is_transient(_http_error_with_status(404))
    assert not TorxChatApp._is_transient(RuntimeError("Erro do Ollama: modelo"))


def _http_error_with_status(status):
    class FakeResponse:
        status_code = status

    return requests.exceptions.HTTPError("erro", response=FakeResponse())


def test_retry_warning_is_reported_to_the_ui(chat_app, monkeypatch):
    chat_app.retry_backoff = 0
    logs = []
    statuses = []

    monkeypatch.setattr(TorxChatApp, "is_running", property(lambda self: True))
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

    responses = [_status_response(503), _ok_stream_response()]
    monkeypatch.setattr(
        torx_chat.requests,
        "post",
        lambda *args, **kwargs: responses.pop(0),
    )

    asyncio.run(chat_app._request_chat("oi"))

    assert len(logs) == 1
    assert logs[0][0] == "WARNING"
    assert "tentativa 1/3" in logs[0][1]
    assert ("RECONNECTING...", "#f59e0b") in statuses


def test_empty_values_fall_back_to_the_documented_defaults(monkeypatch):
    set_chat_env(monkeypatch)
    for name in (
        "LLM_PROVIDER",
        "OLLAMA_BASE_URL",
        "CHATBOT_NAME",
        "TEMPERATURE",
        "MAX_TOKENS",
        "CHAT_NUM_CTX",
        "CHAT_MAX_CONTEXT_CHARS",
        "CHAT_MAX_RETRIES",
        "CHAT_RETRY_BACKOFF",
    ):
        monkeypatch.setenv(name, "")

    app = TorxChatApp()

    assert app.provider == "ollama"
    assert app.base_url == "http://localhost:11434"
    assert app.chatbot_name == "Torx AI"
    assert app.temperature == 0.7
    assert app.max_tokens == 2048
    assert app.num_ctx == TorxChatApp.NUM_CTX
    assert app.max_context_chars == TorxChatApp.MAX_CONTEXT_CHARS
    assert app.max_retries == TorxChatApp.MAX_RETRIES
    assert app.retry_backoff == TorxChatApp.RETRY_BACKOFF_SECONDS


def test_required_variables_still_fail_when_empty(monkeypatch):
    set_chat_env(monkeypatch)
    monkeypatch.setenv("LLM_MODEL", "")

    with pytest.raises(ValueError, match="LLM_MODEL"):
        TorxChatApp()

    set_chat_env(monkeypatch)
    monkeypatch.setenv("AGENT_SYSTEM_PROMPT_CHABOT", "")

    with pytest.raises(ValueError, match="AGENT_SYSTEM_PROMPT_CHATBOT"):
        TorxChatApp()
