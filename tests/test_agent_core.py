import io
import json
import os
from unittest.mock import patch

import pytest
import requests

from Torx_Coder import core
from Torx_Coder.core import AgentCore


def make_agent(tools=None, **kwargs):
    max_iterations = kwargs.pop("max_iterations", 2)
    return AgentCore(
        model="qwen2.5",
        base_url="http://localhost:11434",
        tools=tools,
        max_iterations=max_iterations,
        temperature=0.2,
        **kwargs,
    )


def mock_response(payload, status_code=200):
    """Resposta equivalente ao stream NDJSON do /api/chat do Ollama."""

    response = requests.Response()
    response.status_code = status_code
    body = payload.encode("utf-8") if isinstance(payload, str) else payload
    response._content = body
    response.raw = io.BytesIO(body)
    return response


def _ok_response(text="Resposta"):
    return mock_response(
        json.dumps({"message": {"role": "assistant", "content": text}})
    )


def _tool_call_response(tool_name, arguments):
    return mock_response(
        json.dumps(
            {
                "message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {"function": {"name": tool_name, "arguments": arguments}}
                    ],
                }
            }
        )
    )


class FakeTools:
    def __init__(self, result="resultado"):
        self.result = result
        self.calls = []

    def execute(self, tool_name, arguments):
        self.calls.append((tool_name, arguments))
        return self.result


def test_agent_core_attributes():
    agent = make_agent()
    assert agent.model == "qwen2.5"
    assert agent.base_url == "http://localhost:11434"
    assert agent.max_iterations == 2
    assert agent.temperature == 0.2
    assert len(agent.messages) == 1
    assert agent.messages[0]["role"] == "system"
    assert agent.messages[0]["content"] == AgentCore.DEFAULT_SYSTEM_PROMPT


def test_agent_uses_the_configured_system_prompt():
    agent = make_agent(system_prompt="  prompt do projeto  ")

    assert agent.messages[0] == {
        "role": "system",
        "content": "  prompt do projeto  ",
    }


@patch.object(requests, "post")
def test_request_model_sends_the_system_prompt_first(mock_post):
    mock_post.return_value = _ok_response("ok")

    agent = make_agent(system_prompt="prompt do projeto")
    agent.request_model()

    messages = mock_post.call_args.kwargs["json"]["messages"]
    assert messages[0] == {"role": "system", "content": "prompt do projeto"}


def test_tool_definitions():
    agent = make_agent()
    names = [t["function"]["name"] for t in agent.tool_definitions]
    assert names == [
        "list_files",
        "read_file",
        "write_file",
        "edit_file",
        "delete_file",
        "search_files",
        "search_content",
        "list_directory",
        "inspect_file",
        "check_python",
        "create_directory",
        "rename_file",
        "copy_file",
        "move_file",
        "read_lines",
        "tree_directory",
        "get_file_info",
        "get_file_hash",
        "compare_files",
        "count_lines",
    ]
    assert "run_python" not in names


@patch.object(requests, "post")
def test_request_model_posts_and_returns(mock_post):
    mock_post.return_value = mock_response(
        '{"message": {"role": "assistant", "content": "Resposta do modelo"}}'
    )

    agent = make_agent()
    message = agent.request_model()

    mock_post.assert_called_once()
    args, kwargs = mock_post.call_args
    assert args[0] == "http://localhost:11434/api/chat"
    assert kwargs["json"]["model"] == "qwen2.5"
    assert kwargs["json"]["stream"] is True
    assert kwargs["stream"] is True
    assert message["content"] == "Resposta do modelo"
    assert message["tool_calls"] == []


@patch.object(requests, "post")
def test_request_model_joins_every_streamed_chunk(mock_post):
    mock_post.return_value = mock_response(
        '{"message": {"role": "assistant", "content": "Res"}}\n'
        '{"message": {"role": "assistant", "content": "posta"}}\n'
        '{"message": {"role": "assistant", "content": ""}, "done": true}\n'
    )

    events = []
    agent = make_agent(on_event=events.append)
    message = agent.request_model()

    assert message["content"] == "Resposta"
    assert message["done"] is True
    deltas = [
        event.message for event in events if event.kind == "assistant_delta"
    ]
    assert deltas == ["Res", "posta"]


@patch.object(requests, "post")
def test_request_model_raises_on_http_error(mock_post):
    mock_post.return_value = mock_response("modelo nao encontrado", status_code=404)

    agent = make_agent()

    with pytest.raises(RuntimeError, match="Erro HTTP 404"):
        agent.request_model()


@patch.object(requests, "post")
def test_request_model_raises_on_invalid_payload(mock_post):
    mock_post.return_value = mock_response('{"status": "ok"}')

    agent = make_agent(max_retries=0)

    with pytest.raises(RuntimeError, match="Resposta inválida"):
        agent.request_model()


@patch.object(requests, "post")
def test_request_model_closes_the_stream_on_http_errors(mock_post):
    agent = make_agent(max_retries=0)

    for status_code in (503, 404):
        response = mock_response("erro do servidor", status_code=status_code)

        with patch.object(response, "close", wraps=response.close) as close:
            mock_post.return_value = response

            with pytest.raises(RuntimeError):
                agent.request_model()

        # Sem o close() a conexão do stream fica presa no pool quando a
        # leitura do corpo de erro falha.
        assert close.called


@patch.object(requests, "post")
def test_request_model_rejects_a_corrupt_stream(mock_post):
    mock_post.return_value = mock_response(
        '{"message": {"role": "assistant", "content": "Res"}}\n{"message": {"co'
    )

    agent = make_agent(max_retries=0)

    with pytest.raises(RuntimeError, match="Resposta inválida"):
        agent.request_model()


@patch.object(requests, "post")
def test_request_model_wraps_connection_error(mock_post):
    mock_post.side_effect = requests.ConnectionError("recusada")

    agent = make_agent(max_retries=0)

    with pytest.raises(RuntimeError, match="Falha ao conectar"):
        agent.request_model()


@patch.object(requests, "post")
def test_chat_prints_progress_to_terminal(mock_post, capsys):
    tools = FakeTools(result="a.py")
    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "", "tool_calls": ['
            '{"function": {"name": "list_files", "arguments": {}}}]}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Pronto."}}'
        ),
    ]

    agent = make_agent(tools=tools)
    answer = agent.chat("liste arquivos")

    output = capsys.readouterr().out
    assert answer == "Pronto."
    assert "[TORX] Iteração 1/2" in output
    assert "[TOOL] list_files()" in output
    assert "[OK] list_files -> a.py" in output
    assert "[TORX] Tarefa finalizada." in output


@patch.object(requests, "post")
def test_chat_returns_answer_without_tool_calls(mock_post):
    mock_post.return_value = mock_response(
        '{"message": {"role": "assistant", "content": "Tudo pronto."}}'
    )

    events = []
    agent = make_agent(on_event=events.append)
    answer = agent.chat("Olá")

    assert answer == "Tudo pronto."
    assert agent.messages[-1]["role"] == "assistant"
    # O texto chega em streaming antes do evento final.
    assert [event.kind for event in events] == [
        "thinking",
        "assistant_delta",
        "final",
    ]


@patch.object(requests, "post")
def test_chat_respects_max_iterations(mock_post):
    tools = FakeTools(result="lista")
    mock_post.return_value = mock_response(
        '{"message": {"role": "assistant", "content": "", '
        '"tool_calls": [{"function": {"name": "list_files", "arguments": {}}}]}}'
    )

    events = []
    agent = make_agent(tools=tools, on_event=events.append)
    answer = agent.chat("lista sempre")
    assert "Limite de iterações atingido" in answer
    assert len(tools.calls) == 2
    assert events[-1].kind == "warning"


@patch.object(requests, "post")
def test_chat_runs_tool_and_feeds_result_back(mock_post):
    tools = FakeTools(result="Arquivo salvo: app.py")
    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "", "tool_calls": ['
            '{"function": {"name": "write_file", '
            '"arguments": "{\\"path\\": \\"app.py\\", \\"content\\": \\"x = 1\\"}"}}'
            "]}}"
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Arquivo criado."}}'
        ),
    ]

    events = []
    agent = make_agent(tools=tools, on_event=events.append)
    answer = agent.chat("crie app.py")

    assert answer == "Arquivo criado."
    assert tools.calls == [("write_file", {"path": "app.py", "content": "x = 1"})]
    assert [m["role"] for m in agent.messages] == [
        "system",
        "user",
        "assistant",
        "tool",
        "assistant",
    ]
    tool_message = agent.messages[3]
    assert tool_message["tool_name"] == "write_file"
    assert tool_message["content"] == "Arquivo salvo: app.py"
    kinds = [event.kind for event in events]
    assert "tool_start" in kinds
    assert "tool_end" in kinds
    assert "final" in kinds


@patch.object(requests, "post")
def test_chat_reports_invalid_arguments_to_model(mock_post):
    tools = FakeTools()
    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "", "tool_calls": ['
            '{"function": {"name": "read_file", "arguments": "{invalido"}}]}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Corrigido."}}'
        ),
    ]

    events = []
    agent = make_agent(tools=tools, on_event=events.append)
    answer = agent.chat("leia app.py")

    assert answer == "Corrigido."
    assert tools.calls == []
    assert any(
        event.kind == "tool_error" and "JSON inválido" in event.message
        for event in events
    )
    tool_message = agent.messages[3]
    assert tool_message["role"] == "tool"
    assert "JSON inválido" in tool_message["content"]


@patch.object(requests, "post")
def test_chat_reports_unknown_tool_to_model(mock_post):
    tools = FakeTools()
    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "", "tool_calls": ['
            '{"function": {"name": "ferramenta_invalida", "arguments": {}}}]}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Ok."}}'
        ),
    ]

    events = []
    agent = make_agent(tools=tools, on_event=events.append)
    answer = agent.chat("faça algo")

    assert answer == "Ok."
    assert tools.calls == []
    assert any(
        event.kind == "tool_error" and "desconhecida" in event.message
        for event in events
    )


@patch.object(requests, "post")
def test_chat_truncates_large_tool_results(mock_post):
    tools = FakeTools(result="x" * 100)
    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "", "tool_calls": ['
            '{"function": {"name": "read_file", '
            '"arguments": {"path": "big.py"}}}]}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Fim."}}'
        ),
    ]

    agent = make_agent(tools=tools)
    agent.MAX_TOOL_RESULT_CHARS = 10
    agent.chat("leia big.py")

    tool_message = agent.messages[3]
    assert tool_message["content"].startswith("x" * 10)
    assert "Resultado truncado" in tool_message["content"]


@patch.object(requests, "post")
def test_chat_reports_tool_exception(mock_post):
    class BrokenTools:
        def execute(self, tool_name, arguments):
            raise OSError("falhou")

    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "", "tool_calls": ['
            '{"function": {"name": "list_files", "arguments": {}}}]}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Fim."}}'
        ),
    ]

    events = []
    agent = make_agent(tools=BrokenTools(), on_event=events.append)
    answer = agent.chat("liste")

    assert answer == "Fim."
    assert any(
        event.kind == "tool_error" and "falhou" in event.message
        for event in events
    )


def test_chat_ignores_callback_errors(capsys):
    def raise_error(event):
        raise ValueError("callback quebrado")

    agent = make_agent(on_event=raise_error)

    with patch.object(requests, "post") as mock_post:
        mock_post.return_value = mock_response(
            '{"message": {"role": "assistant", "content": "Ok."}}'
        )
        assert agent.chat("oi") == "Ok."

    assert "callback quebrado" in capsys.readouterr().err


@patch.object(requests, "post")
def test_chat_sanitizes_control_characters_in_progress(mock_post):
    tools = FakeTools(result="resultado \x1b[31mvermelho\x07")
    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", '
            '"content": "vou ler \\u001b[31m", "tool_calls": ['
            '{"function": {"name": "list_files", "arguments": {}}}]}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Fim."}}'
        ),
    ]

    events = []
    agent = make_agent(tools=tools, on_event=events.append)
    answer = agent.chat("liste")

    assert answer == "Fim."
    assert all("\x1b" not in event.message for event in events)
    assert all("\x07" not in event.message for event in events)


def test_emit_prints_sanitized_message_without_callback(capsys):
    agent = make_agent()
    agent.emit("assistant", "hello\x1b[31mWORLD\x07")

    output = capsys.readouterr().out
    assert output == "[TORX] hello[31mWORLD\n"


@patch.object(requests, "post")
def test_chat_prints_sanitized_output(mock_post, capsys):
    tools = FakeTools(result="ok \x1b[31m")
    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "", "tool_calls": ['
            '{"function": {"name": "list_files", "arguments": {}}}]}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Fim."}}'
        ),
    ]

    agent = make_agent(tools=tools)
    agent.chat("liste")

    output = capsys.readouterr().out
    assert "\x1b" not in output


def test_error_result_requires_error_prefix():
    assert AgentCore._is_error_result("Erro: falha")
    assert AgentCore._is_error_result("  erro: minusculo")
    assert not AgentCore._is_error_result("Erro de leitura no arquivo")
    assert not AgentCore._is_error_result("conteudo normal")


def test_reset_keeps_only_system_message():
    agent = make_agent()
    agent.messages.append({"role": "user", "content": "oi"})
    agent.reset()
    assert len(agent.messages) == 1
    assert agent.messages[0]["role"] == "system"


@patch.object(requests, "post")
def test_request_model_reports_timeout(mock_post):
    mock_post.side_effect = requests.Timeout("lento")

    with pytest.raises(RuntimeError, match="Tempo limite excedido"):
        make_agent(max_retries=0).request_model()


@patch.object(requests, "post")
def test_request_model_reports_api_error_payload(mock_post):
    mock_post.return_value = mock_response(
        '{"error": "model requires more memory"}'
    )

    with pytest.raises(RuntimeError, match="model requires more memory"):
        make_agent().request_model()


@patch.object(requests, "post")
def test_chat_normalizes_non_string_content(mock_post):
    mock_post.return_value = mock_response(
        '{"message": {"role": "assistant", "content": 123}}'
    )

    agent = make_agent()
    answer = agent.chat("oi")

    assert answer == "123"
    assert agent.messages[-1]["content"] == "123"


def test_summarize_arguments_truncates_non_string_values():
    agent = make_agent()

    summary = agent._summarize_arguments(
        "write_file",
        {"path": "app.py", "payload": ["x"] * 200},
    )

    assert len(summary) < 200
    assert summary.startswith("write_file(")


@patch.object(requests, "post")
def test_chat_runs_real_file_tools_end_to_end(mock_post, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AGENT_MODEL", raising=False)

    from Torx_Coder.tools import Tools
    from Torx_Coder.workspace import Workspace

    tools = Tools(Workspace(tmp_path))
    agent = AgentCore(
        model="qwen2.5",
        base_url="http://localhost:11434",
        tools=tools,
        max_iterations=6,
        temperature=0.2,
    )

    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "", "tool_calls": ['
            '{"function": {"name": "create_directory", '
            '"arguments": {"path": "pkg"}}}]}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "", "tool_calls": ['
            '{"function": {"name": "write_file", "arguments": '
            '{"path": "pkg/app.py", "content": "x = 1\\n"}}}]}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "", "tool_calls": ['
            '{"function": {"name": "check_python", '
            '"arguments": {"path": "pkg/app.py"}}}]}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Criado."}}'
        ),
    ]

    events = []
    agent.on_event = events.append
    answer = agent.chat("crie pkg/app.py")

    assert answer == "Criado."
    assert (tmp_path / "pkg" / "app.py").read_text() == "x = 1\n"
    assert not [
        event for event in events if event.kind == "tool_error"
    ]
    tool_results = [
        message["content"]
        for message in agent.messages
        if message["role"] == "tool"
    ]
    assert tool_results == [
        "Diretório criado: pkg",
        "Arquivo salvo: pkg/app.py",
        "Sintaxe válida: pkg/app.py",
    ]


@patch.object(requests, "post")
def test_chat_recovers_when_tool_reports_error(mock_post, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AGENT_MODEL", raising=False)

    from Torx_Coder.tools import Tools
    from Torx_Coder.workspace import Workspace

    agent = AgentCore(
        model="qwen2.5",
        base_url="http://localhost:11434",
        tools=Tools(Workspace(tmp_path)),
        max_iterations=4,
        temperature=0.2,
    )

    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "", "tool_calls": ['
            '{"function": {"name": "read_file", '
            '"arguments": {"path": "nao_existe.py"}}}]}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Arquivo ausente."}}'
        ),
    ]

    events = []
    agent.on_event = events.append
    answer = agent.chat("leia nao_existe.py")

    assert answer == "Arquivo ausente."
    assert any(event.kind == "tool_error" for event in events)
    assert agent.messages[3]["content"] == "Erro: arquivo não encontrado."


def test_agent_ignores_env_file_from_the_workspace(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text(
        "AGENT_MODEL=modelo-do-workspace\n"
        "HTTP_PROXY=http://proxy.invalid:8080\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AGENT_MODEL", raising=False)
    monkeypatch.delenv("HTTP_PROXY", raising=False)

    agent = make_agent()

    assert agent.model == "qwen2.5"
    assert os.environ.get("HTTP_PROXY") is None


def test_agent_reads_model_from_the_application_env_file(tmp_path, monkeypatch):
    env_file = tmp_path / "app.env"
    env_file.write_text("AGENT_MODEL=modelo-do-app\n", encoding="utf-8")
    monkeypatch.setattr(core, "ENV_PATH", env_file)
    monkeypatch.delenv("AGENT_MODEL", raising=False)

    try:
        assert make_agent().model == "modelo-do-app"
    finally:
        os.environ.pop("AGENT_MODEL", None)


def test_load_dotenv_reads_the_given_file(tmp_path, monkeypatch):
    env_file = tmp_path / "custom.env"
    env_file.write_text("TORX_TEST_DOTENV='valor'\n", encoding="utf-8")
    monkeypatch.delenv("TORX_TEST_DOTENV", raising=False)

    try:
        core._load_dotenv(env_file)
        assert os.environ["TORX_TEST_DOTENV"] == "valor"
    finally:
        os.environ.pop("TORX_TEST_DOTENV", None)


def test_explanation_that_mentions_a_python_file_is_not_an_action_promise():
    assert not AgentCore._looks_like_unexecuted_action(
        "O arquivo app.py contém uma função que soma dois números."
    )
    assert AgentCore._looks_like_unexecuted_action("Vou criar o arquivo.")


def test_action_promise_is_detected_in_english_too():
    assert AgentCore._looks_like_unexecuted_action("I will create the file now.")
    assert AgentCore._looks_like_unexecuted_action("Let me update app.py.")
    assert not AgentCore._looks_like_unexecuted_action(
        "The file app.py defines a function that adds two numbers."
    )


@patch.object(requests, "post")
def test_explanation_is_not_nudged_into_calling_a_tool(mock_post):
    mock_post.return_value = mock_response(
        '{"message": {"role": "assistant", '
        '"content": "O arquivo app.py soma dois números."}}'
    )

    events = []
    agent = make_agent(max_iterations=3, on_event=events.append)
    answer = agent.chat("explique app.py")

    assert answer == "O arquivo app.py soma dois números."
    # O texto chega em streaming antes do evento final.
    assert [event.kind for event in events] == [
        "thinking",
        "assistant_delta",
        "final",
    ]
    assert mock_post.call_count == 1


@patch.object(requests, "post")
def test_nudge_instruction_is_removed_from_history(mock_post):
    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "Vou criar o arquivo."}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Feito."}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Ok."}}'
        ),
    ]

    events = []
    agent = make_agent(max_iterations=3, on_event=events.append)
    assert agent.chat("crie algo") == "Feito."

    assert any(event.kind == "warning" for event in events)
    assert all(
        AgentCore._NUDGE_INSTRUCTION not in str(message.get("content", ""))
        for message in agent.messages
    )

    agent.chat("e agora?")

    assert all(
        AgentCore._NUDGE_INSTRUCTION not in str(message.get("content", ""))
        for message in agent.messages
    )


# ---------------------------------------------------------------------------
# Orçamento de contexto (AGENT_MAX_CONTEXT_CHARS)
# ---------------------------------------------------------------------------

def _tool_message(content, tool_name="read_file"):
    return {"role": "tool", "tool_name": tool_name, "content": content}


def test_context_budget_defaults_and_env_override(monkeypatch):
    monkeypatch.delenv("AGENT_MAX_CONTEXT_CHARS", raising=False)
    assert make_agent().max_context_chars == AgentCore.MAX_CONTEXT_CHARS

    monkeypatch.setenv("AGENT_MAX_CONTEXT_CHARS", "1500")
    assert make_agent().max_context_chars == 1500

    monkeypatch.setenv("AGENT_MAX_CONTEXT_CHARS", "abc")
    with pytest.raises(ValueError, match="AGENT_MAX_CONTEXT_CHARS"):
        make_agent()


# ---------------------------------------------------------------------------
# Janela de contexto (AGENT_NUM_CTX)
# ---------------------------------------------------------------------------

def test_num_ctx_defaults_to_the_shipped_model_window(monkeypatch):
    monkeypatch.delenv("AGENT_NUM_CTX", raising=False)

    agent = make_agent()

    assert agent.num_ctx == AgentCore.NUM_CTX
    # O orçamento de histórico não pode passar do que a janela comporta: o
    # Ollama truncaria o prompt por conta própria.
    assert agent.max_context_chars == int(
        AgentCore.NUM_CTX * AgentCore.CHARS_PER_TOKEN * AgentCore.CONTEXT_BUDGET_RATIO
    )


def test_num_ctx_env_scales_the_default_context_budget(monkeypatch):
    monkeypatch.delenv("AGENT_MAX_CONTEXT_CHARS", raising=False)
    monkeypatch.setenv("AGENT_NUM_CTX", "16384")

    agent = make_agent()

    assert agent.num_ctx == 16384
    assert agent.max_context_chars > AgentCore.MAX_CONTEXT_CHARS


def test_explicit_context_budget_wins_over_num_ctx(monkeypatch):
    monkeypatch.delenv("AGENT_MAX_CONTEXT_CHARS", raising=False)
    monkeypatch.setenv("AGENT_NUM_CTX", "16384")

    agent = make_agent(max_context_chars=2000)

    assert agent.max_context_chars == 2000


def test_num_ctx_rejects_invalid_values(monkeypatch):
    monkeypatch.setenv("AGENT_NUM_CTX", "zero")
    with pytest.raises(ValueError, match="AGENT_NUM_CTX"):
        make_agent()

    monkeypatch.delenv("AGENT_NUM_CTX", raising=False)

    with pytest.raises(ValueError, match="positivo"):
        make_agent(num_ctx=0)

    with pytest.raises(TypeError):
        make_agent(num_ctx="4096")


@patch.object(requests, "post")
def test_num_ctx_is_sent_to_the_model(mock_post):
    mock_post.return_value = _ok_response()

    make_agent().chat("oi")

    payload = mock_post.call_args.kwargs["json"]
    assert payload["options"]["num_ctx"] == AgentCore.NUM_CTX


def test_context_budget_rejects_invalid_explicit_values(monkeypatch):
    monkeypatch.delenv("AGENT_MAX_CONTEXT_CHARS", raising=False)

    with pytest.raises(ValueError, match="positivo"):
        make_agent(max_context_chars=0)

    with pytest.raises(TypeError):
        make_agent(max_context_chars="1000")


def test_message_size_counts_content_and_tool_call_arguments():
    agent = make_agent()

    assert agent._message_size({"role": "tool", "content": "x" * 10}) == 10
    assert agent._message_size({"role": "assistant", "content": None}) == 0

    with_calls = agent._message_size(
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"function": {"name": "read_file", "arguments": {"p": "y" * 100}}}
            ],
        }
    )

    assert with_calls >= 100


def test_context_budget_compacts_old_tool_results():
    agent = make_agent()
    agent.messages.append({"role": "user", "content": "tarefa"})

    for index in range(5):
        agent.messages.append(_tool_message(f"saida-{index}-" + "x" * 200))

    # Espaço para apenas dois resultados antigos serem compactados.
    agent.max_context_chars = agent.history_size() - 300

    compacted = agent.apply_context_budget()

    tool_messages = [m for m in agent.messages if m["role"] == "tool"]

    assert compacted == 2
    assert agent.compacted_tool_results == 2
    assert len(tool_messages) == 5
    assert all(
        m["content"].startswith(AgentCore.COMPACTED_TOOL_RESULT_PREFIX)
        for m in tool_messages[:2]
    )
    assert [m["content"][:8] for m in tool_messages[2:]] == [
        "saida-2-",
        "saida-3-",
        "saida-4-",
    ]


def test_context_budget_does_not_recompact_a_placeholder():
    agent = make_agent()
    agent.messages.append({"role": "user", "content": "tarefa"})

    for index in range(5):
        agent.messages.append(_tool_message(f"saida-{index}-" + "x" * 200))

    agent.max_context_chars = agent.history_size() - 300
    agent.apply_context_budget()

    assert agent.apply_context_budget() == 0
    assert agent.compacted_tool_results == 2


def test_context_budget_drops_old_turns_and_keeps_the_current_one():
    agent = make_agent()
    agent.messages.append({"role": "user", "content": "tarefa antiga"})
    agent.messages.append({"role": "assistant", "content": "y" * 500})
    agent.messages.append({"role": "user", "content": "tarefa atual"})
    agent.messages.append({"role": "assistant", "content": "feito"})

    agent.max_context_chars = agent.history_size() - 100

    assert agent.apply_context_budget() >= 1
    assert agent.dropped_turns == 1
    assert agent.messages[0]["role"] == "system"
    assert [m["role"] for m in agent.messages[1:]] == ["user", "assistant"]
    assert agent.messages[1]["content"] == "tarefa atual"


def test_context_budget_never_drops_the_current_turn():
    agent = make_agent()
    agent.messages.append({"role": "user", "content": "tarefa " + "z" * 2000})
    agent.messages.append(_tool_message("w" * 2000))

    agent.max_context_chars = 100
    agent.apply_context_budget()

    assert [m["role"] for m in agent.messages] == ["system", "user", "tool"]


def test_context_budget_is_a_noop_below_the_limit():
    agent = make_agent()
    agent.messages.append({"role": "user", "content": "oi"})
    agent.messages.append(_tool_message("ok"))

    agent.max_context_chars = agent.history_size()

    assert agent.apply_context_budget() == 0
    assert agent.compacted_tool_results == 0
    assert agent.dropped_turns == 0


@patch.object(requests, "post")
def test_chat_compacts_history_when_it_exceeds_the_budget(mock_post):
    tools = FakeTools(result="x" * 400)
    # Cada iteração lê um caminho diferente: o objetivo aqui é o orçamento de
    # contexto, não a proteção contra chamadas repetidas.
    mock_post.side_effect = [
        _tool_call_response("read_file", {"path": f"f{index}.txt"})
        for index in range(6)
    ]

    events = []
    agent = make_agent(tools=tools, max_iterations=6, on_event=events.append)
    agent.max_context_chars = agent.history_size() + 1200

    agent.chat("liste tudo")

    assert agent.compacted_tool_results > 0
    assert any(
        event.kind == "warning" and "Histórico acima de" in event.message
        for event in events
    )
    # O resultado mais recente continua completo para o próximo passo.
    assert agent.messages[-1]["role"] == "tool"
    assert agent.messages[-1]["content"] == "x" * 400
    assert agent.messages[0]["role"] == "system"


@patch.object(requests, "post")
def test_nudge_instruction_is_removed_even_after_context_trimming(mock_post):
    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "Vou criar o arquivo."}}'
        ),
        mock_response(
            '{"message": {"role": "assistant", "content": "Feito."}}'
        ),
    ]

    events = []
    agent = make_agent(max_iterations=3, on_event=events.append)
    agent.messages.append({"role": "user", "content": "pedido antigo"})
    agent.messages.append({"role": "assistant", "content": "y" * 2000})

    # Cabe até o turno atual; a instrução temporária estoura o orçamento e
    # força o descarte do turno antigo na iteração seguinte.
    agent.max_context_chars = (
        agent.history_size()
        + len("crie algo")
        + len(AgentCore._NUDGE_INSTRUCTION)
        - 1
    )

    assert agent.chat("crie algo") == "Feito."
    assert agent.dropped_turns == 1
    assert agent.messages[0]["role"] == "system"
    assert all(
        AgentCore._NUDGE_INSTRUCTION not in str(message.get("content", ""))
        for message in agent.messages
    )


@patch.object(requests, "post")
def test_nudge_instruction_is_removed_when_the_request_fails(mock_post):
    mock_post.side_effect = [
        mock_response(
            '{"message": {"role": "assistant", "content": "Vou criar o arquivo."}}'
        ),
        requests.ConnectionError("conexao caiu"),
    ]

    agent = make_agent(max_iterations=3, max_retries=0, retry_backoff=0)

    with pytest.raises(RuntimeError, match="Falha ao conectar"):
        agent.chat("crie algo")

    assert all(
        AgentCore._NUDGE_INSTRUCTION not in str(message.get("content", ""))
        for message in agent.messages
    )
    # O turno inteiro sai do histórico: o pedido ficaria sem resposta e o
    # modelo seguinte responderia aos dois pedidos.
    assert [message["role"] for message in agent.messages] == ["system"]


@patch.object(requests, "post")
def test_failed_task_leaves_no_orphan_user_message(mock_post):
    mock_post.side_effect = requests.ConnectionError("recusada")

    agent = make_agent(max_retries=0, retry_backoff=0)
    before = [dict(message) for message in agent.messages]

    with pytest.raises(RuntimeError, match="Falha ao conectar"):
        agent.chat("tarefa que falha")

    assert agent.messages == before
    assert "tarefa que falha" not in json.dumps(agent.messages)


@patch.object(requests, "post")
def test_failed_task_after_a_tool_call_drops_the_whole_turn(mock_post):
    mock_post.side_effect = [
        _tool_call_response("list_files", "{}"),
        requests.ConnectionError("recusada"),
    ]

    tools = FakeTools(result="a.py")
    agent = make_agent(tools=tools, max_iterations=4, max_retries=0, retry_backoff=0)

    with pytest.raises(RuntimeError, match="Falha ao conectar"):
        agent.chat("liste os arquivos")

    assert [message["role"] for message in agent.messages] == ["system"]
    assert tools.calls == [("list_files", {})]


@patch.object(requests, "post")
def test_failed_task_keeps_previous_completed_turns(mock_post):
    mock_post.side_effect = [
        _ok_response("primeira resposta"),
        requests.ConnectionError("recusada"),
    ]

    agent = make_agent(max_retries=0, retry_backoff=0)

    assert agent.chat("primeira tarefa") == "primeira resposta"

    with pytest.raises(RuntimeError, match="Falha ao conectar"):
        agent.chat("segunda tarefa")

    assert [message["role"] for message in agent.messages] == [
        "system",
        "user",
        "assistant",
    ]
    assert agent.messages[1]["content"] == "primeira tarefa"

    assert all(
        "segunda tarefa" not in str(message.get("content", ""))
        for message in agent.messages
    )


@patch.object(requests, "post")
def test_failed_turn_is_rolled_back_after_context_trimming(mock_post):
    """O descarte por identidade sobrevive ao corte de contexto do turno."""

    mock_post.side_effect = [
        _ok_response("ok antigo"),
        _ok_response("ok antigo"),
        _tool_call_response("list_files", "{}"),
        requests.ConnectionError("recusada"),
    ]

    tools = FakeTools(result="b" * 400)
    agent = make_agent(tools=tools, max_iterations=4, max_retries=0, retry_backoff=0)

    for index in range(2):
        assert agent.chat(f"tarefa antiga {index}") == "ok antigo"

    agent.max_context_chars = agent.history_size() - 1

    with pytest.raises(RuntimeError, match="Falha ao conectar"):
        agent.chat("tarefa atual")

    assert agent.dropped_turns >= 1
    assert all(
        "tarefa atual" not in str(message.get("content", ""))
        for message in agent.messages
    )
    assert agent.messages[0]["role"] == "system"


def test_load_dotenv_accepts_a_utf8_bom(tmp_path, monkeypatch):
    env_file = tmp_path / "bom.env"
    env_file.write_bytes(b"\xef\xbb\xbfTORX_TEST_BOM=valor\n")
    monkeypatch.delenv("TORX_TEST_BOM", raising=False)

    try:
        core._load_dotenv(env_file)

        assert os.environ["TORX_TEST_BOM"] == "valor"
        assert "\ufeffTORX_TEST_BOM" not in os.environ
    finally:
        os.environ.pop("TORX_TEST_BOM", None)


def test_load_dotenv_accepts_export_prefix_and_inline_comments(
    tmp_path, monkeypatch
):
    env_file = tmp_path / "shell.env"
    env_file.write_text(
        "export TORX_TEST_EXPORT=modelo:1b\t# tag removida\n"
        "TORX_TEST_INLINE=Torx.ai:latest # modelo do chatbot\n"
        "TORX_TEST_HASH=abc#123\n",
        encoding="utf-8",
    )
    names = ["TORX_TEST_EXPORT", "TORX_TEST_INLINE", "TORX_TEST_HASH"]
    for name in names:
        monkeypatch.delenv(name, raising=False)

    try:
        core._load_dotenv(env_file)

        assert os.environ["TORX_TEST_EXPORT"] == "modelo:1b"
        assert os.environ["TORX_TEST_INLINE"] == "Torx.ai:latest"
        # "#" sem espaço antes faz parte do valor.
        assert os.environ["TORX_TEST_HASH"] == "abc#123"
        assert "export TORX_TEST_EXPORT" not in os.environ
    finally:
        for name in names:
            os.environ.pop(name, None)


def test_load_dotenv_ignores_an_undecodable_file(tmp_path, monkeypatch):
    env_file = tmp_path / "utf16.env"
    env_file.write_bytes("TORX_TEST_BROKEN=valor\n".encode("utf-16"))
    monkeypatch.delenv("TORX_TEST_BROKEN", raising=False)

    core._load_dotenv(env_file)

    assert "TORX_TEST_BROKEN" not in os.environ


def _parse_env_value(raw_line):
    assignment = core._parse_env_line(raw_line)
    return None if assignment is None else assignment[1]


def test_env_parser_matches_python_dotenv_quoting():
    dotenv_values = pytest.importorskip("dotenv").dotenv_values

    samples = [
        'KEY="valor"',
        'KEY="valor" # comentario',
        "KEY='valor'  # comentario",
        "KEY=valor # comentario",
        'KEY="valor # nao e comentario"',
        'export KEY="valor" # c',
        'KEY="valor"# sem espaco',
        "KEY=abc#123",
        'KEY=""',
        'KEY="a=b"',
        'KEY="v"x',
        'KEY="unclosed',
        'KEY="a\\"b"',
        "KEY='a\\'b'",
        "KEY='a\\nb'",
        'KEY=#abc',
        'KEY= #abc',
    ]

    for sample in samples:
        expected = dotenv_values(stream=io.StringIO(sample + "\n")).get("KEY")
        assert _parse_env_value(sample) == expected, sample


def test_load_dotenv_drops_quotes_before_an_inline_comment(tmp_path, monkeypatch):
    env_file = tmp_path / "quoted.env"
    env_file.write_text(
        'AGENT_MODEL="qwen2.5-coder:3b"  # modelo do agente\n'
        "export MODEL_QUOTED='Torx.ai:latest'\t# tag fixa\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("AGENT_MODEL", raising=False)
    monkeypatch.delenv("MODEL_QUOTED", raising=False)

    try:
        core._load_dotenv(env_file)

        assert os.environ["AGENT_MODEL"] == "qwen2.5-coder:3b"
        assert os.environ["MODEL_QUOTED"] == "Torx.ai:latest"
    finally:
        os.environ.pop("AGENT_MODEL", None)
        os.environ.pop("MODEL_QUOTED", None)


def test_agent_model_ignores_quotes_and_trailing_comment(tmp_path, monkeypatch):
    env_file = tmp_path / "app.env"
    env_file.write_text(
        'AGENT_MODEL="modelo-do-app"  # comentario\n', encoding="utf-8"
    )
    monkeypatch.delenv("AGENT_MODEL", raising=False)

    try:
        core._load_dotenv(env_file)

        assert make_agent().model == "modelo-do-app"
    finally:
        os.environ.pop("AGENT_MODEL", None)

# ---------------------------------------------------------------------------
# Repetição de falhas temporárias (AGENT_MAX_RETRIES / AGENT_RETRY_BACKOFF)
# ---------------------------------------------------------------------------

@patch.object(requests, "post")
def test_request_model_retries_transient_connection_error(mock_post):
    mock_post.side_effect = [
        requests.ConnectionError("recusada"),
        _ok_response("Depois da retentativa"),
    ]

    events = []
    agent = make_agent(max_retries=1, retry_backoff=0, on_event=events.append)
    message = agent.request_model()

    assert message["content"] == "Depois da retentativa"
    assert mock_post.call_count == 2
    assert agent.model_request_retries == 1
    assert any(
        event.kind == "warning" and "Falha temporária" in event.message
        for event in events
    )


@patch.object(requests, "post")
def test_request_model_retries_retryable_http_status(mock_post):
    mock_post.side_effect = [
        mock_response("modelo carregando", status_code=503),
        _ok_response("Pronto"),
    ]

    agent = make_agent(max_retries=1, retry_backoff=0)
    assert agent.request_model()["content"] == "Pronto"
    assert mock_post.call_count == 2
    assert agent.model_request_retries == 1


@patch.object(requests, "post")
def test_request_model_does_not_retry_permanent_http_error(mock_post):
    mock_post.return_value = mock_response("modelo nao encontrado", status_code=404)

    agent = make_agent(max_retries=3, retry_backoff=0)

    with pytest.raises(RuntimeError, match="Erro HTTP 404"):
        agent.request_model()

    assert mock_post.call_count == 1
    assert agent.model_request_retries == 0


@patch.object(requests, "post")
def test_request_model_gives_up_after_the_last_retry(mock_post):
    mock_post.side_effect = requests.ConnectionError("recusada")

    agent = make_agent(max_retries=2, retry_backoff=0)

    with pytest.raises(RuntimeError, match="Falha ao conectar"):
        agent.request_model()

    assert mock_post.call_count == 3
    assert agent.model_request_retries == 2


@patch.object(requests, "post")
def test_request_model_backoff_grows_between_attempts(mock_post, monkeypatch):
    delays = []
    monkeypatch.setattr(core.time, "sleep", delays.append)
    mock_post.side_effect = [
        requests.ConnectionError("recusada"),
        requests.Timeout("lento"),
        _ok_response("Terceira tentativa"),
    ]

    agent = make_agent(max_retries=2, retry_backoff=0.5)

    assert agent.request_model()["content"] == "Terceira tentativa"
    assert delays == [0.5, 1.0]


@patch.object(requests, "post")
def test_chat_survives_a_transient_model_failure(mock_post):
    tools = FakeTools(result="Arquivo salvo: app.py")
    mock_post.side_effect = [
        requests.ConnectionError("recusada"),
        _ok_response("Arquivo criado."),
    ]

    agent = make_agent(tools=tools, max_retries=1, retry_backoff=0)
    answer = agent.chat("crie app.py")

    assert answer == "Arquivo criado."
    assert agent.model_request_retries == 1
    assert mock_post.call_count == 2


def test_retry_settings_default_and_env_override(monkeypatch):
    monkeypatch.delenv("AGENT_MAX_RETRIES", raising=False)
    monkeypatch.delenv("AGENT_RETRY_BACKOFF", raising=False)

    agent = make_agent()
    assert agent.max_retries == AgentCore.MAX_RETRIES
    assert agent.retry_backoff == AgentCore.RETRY_BACKOFF_SECONDS

    monkeypatch.setenv("AGENT_MAX_RETRIES", "4")
    monkeypatch.setenv("AGENT_RETRY_BACKOFF", "0.25")

    configured = make_agent()
    assert configured.max_retries == 4
    assert configured.retry_backoff == 0.25


def test_retry_settings_reject_invalid_values(monkeypatch):
    with pytest.raises(ValueError, match="AGENT_MAX_RETRIES"):
        monkeypatch.setenv("AGENT_MAX_RETRIES", "muitas")
        make_agent()

    monkeypatch.delenv("AGENT_MAX_RETRIES")
    with pytest.raises(TypeError):
        make_agent(max_retries="2")
    with pytest.raises(ValueError):
        make_agent(max_retries=-1)

    with pytest.raises(ValueError, match="AGENT_RETRY_BACKOFF"):
        monkeypatch.setenv("AGENT_RETRY_BACKOFF", "rapido")
        make_agent()

    monkeypatch.delenv("AGENT_RETRY_BACKOFF")
    with pytest.raises(TypeError):
        make_agent(retry_backoff="1")
    with pytest.raises(ValueError):
        make_agent(retry_backoff=-0.5)


# ---------------------------------------------------------------------------
# Proteção contra chamadas de ferramenta repetidas
# ---------------------------------------------------------------------------

def test_call_signature_ignores_argument_order():
    first = AgentCore._call_signature("read_file", {"path": "a.py", "x": 1})
    second = AgentCore._call_signature("read_file", {"x": 1, "path": "a.py"})

    assert first == second
    assert first != AgentCore._call_signature("read_file", {"path": "b.py"})
    assert first != AgentCore._call_signature("write_file", {"path": "a.py", "x": 1})


@patch.object(requests, "post")
def test_identical_tool_calls_are_not_executed_forever(mock_post):
    tools = FakeTools(result="a.py")
    mock_post.return_value = _tool_call_response("list_files", {})

    events = []
    agent = make_agent(tools=tools, max_iterations=8, on_event=events.append)
    answer = agent.chat("liste arquivos")

    # A terceira chamada idêntica não é executada: o modelo recebe um erro
    # explicando a repetição.
    assert len(tools.calls) == 2
    assert "Loop de ferramentas detectado" in answer
    assert any(
        event.kind == "warning" and "repetida" in event.message
        for event in events
    )
    # O histórico continua válido: a última mensagem é a resposta da ferramenta.
    assert agent.messages[-1]["role"] == "tool"
    assert agent.messages[-1]["content"].startswith("Erro: loop detectado")


@patch.object(requests, "post")
def test_repeated_call_correction_is_sent_to_the_model(mock_post):
    tools = FakeTools(result="a.py")
    mock_post.return_value = _tool_call_response("list_files", {})

    agent = make_agent(tools=tools, max_iterations=4)
    agent.chat("liste arquivos")

    corrections = [
        str(message.get("content", ""))
        for message in agent.messages
        if message.get("role") == "tool"
        and "chamada idêntica" in str(message.get("content", ""))
    ]
    assert corrections
    assert "mude de estratégia" in corrections[0]
    # As duas primeiras chamadas idênticas ainda são executadas de verdade.
    assert len(tools.calls) == 2


@patch.object(requests, "post")
def test_distinct_calls_are_all_executed(mock_post):
    tools = FakeTools(result="ok")
    mock_post.side_effect = [
        _tool_call_response("read_file", {"path": "a.py"}),
        _tool_call_response("read_file", {"path": "b.py"}),
        _tool_call_response("read_file", {"path": "c.py"}),
        _ok_response("Feito."),
    ]

    agent = make_agent(tools=tools, max_iterations=6)
    answer = agent.chat("leia os arquivos")

    assert answer == "Feito."
    assert [call[1]["path"] for call in tools.calls] == ["a.py", "b.py", "c.py"]


@patch.object(requests, "post")
def test_repeated_call_does_not_mask_a_real_retry_after_progress(mock_post):
    tools = FakeTools(result="ok")
    mock_post.side_effect = [
        _tool_call_response("read_file", {"path": "a.py"}),
        _tool_call_response("read_file", {"path": "a.py"}),
        _tool_call_response("read_file", {"path": "b.py"}),
        _ok_response("Feito."),
    ]

    agent = make_agent(tools=tools, max_iterations=6)
    assert agent.chat("leia") == "Feito."
    assert [call[1]["path"] for call in tools.calls] == ["a.py", "a.py", "b.py"]


@patch.object(requests, "post")
def test_request_model_retries_truncated_body(mock_post):
    mock_post.side_effect = [
        mock_response('{"message": {"role": "assistant", "content": "corte'),
        _ok_response("Corpo completo"),
    ]

    agent = make_agent(max_retries=1, retry_backoff=0)

    assert agent.request_model()["content"] == "Corpo completo"
    assert mock_post.call_count == 2


@patch.object(requests, "post")
def test_streamed_answer_is_printed_as_a_single_terminal_line(mock_post, capsys):
    """Cada fragmento do stream é incremental, não uma linha de progresso."""

    mock_post.return_value = mock_response(
        "\n".join(
            json.dumps({"message": {"role": "assistant", "content": part}})
            for part in ("Ola", ", ", "mundo", "!")
        )
    )

    agent = make_agent()
    assert agent.chat("oi") == "Ola, mundo!"

    output = capsys.readouterr().out
    # Uma linha para a iteração, uma para a resposta inteira e uma para o fim.
    assert output.splitlines() == [
        "[TORX] Iteração 1/2: aguardando o modelo...",
        "[TORX] Ola, mundo!",
        "[TORX] Tarefa finalizada.",
    ]


@patch.object(requests, "post")
def test_thinking_deltas_are_not_printed_to_the_terminal(mock_post, capsys):
    mock_post.return_value = mock_response(
        "\n".join(
            [
                json.dumps(
                    {"message": {"role": "assistant", "thinking": "pensando"}}
                ),
                json.dumps({"message": {"role": "assistant", "content": "Feito."}}),
            ]
        )
    )

    agent = make_agent()
    assert agent.chat("oi") == "Feito."

    output = capsys.readouterr().out
    assert "pensando" not in output
    assert "[TORX] Feito." in output


@patch.object(requests, "post")
def test_text_before_a_tool_call_is_not_printed_twice(mock_post, capsys):
    """O texto já chega em streaming; repeti-lo como prévia duplicaria a saída."""

    mock_post.side_effect = [
        mock_response(
            "\n".join(
                [
                    json.dumps(
                        {
                            "message": {
                                "role": "assistant",
                                "content": "Vou listar os arquivos.",
                            }
                        }
                    ),
                    json.dumps(
                        {
                            "message": {
                                "role": "assistant",
                                "content": "",
                                "tool_calls": [
                                    {
                                        "function": {
                                            "name": "list_files",
                                            "arguments": {},
                                        }
                                    }
                                ],
                            }
                        }
                    ),
                ]
            )
        ),
        _ok_response("Pronto."),
    ]

    agent = make_agent(tools=FakeTools(result="a.py"))
    assert agent.chat("liste") == "Pronto."

    output = capsys.readouterr().out
    assert output.count("Vou listar os arquivos.") == 1


def test_tool_result_cap_never_exceeds_the_context_budget():
    """Um único resultado não pode consumir mais que o orçamento inteiro."""

    agent = make_agent()
    agent.MAX_TOOL_RESULT_CHARS = 12000

    truncated = agent._truncate_tool_result("x" * 20000)
    limit = min(agent.MAX_TOOL_RESULT_CHARS, agent.max_context_chars)

    assert agent.max_context_chars < 12000
    assert truncated.startswith("x" * limit)
    assert "Resultado truncado" in truncated
    assert len(truncated) < 12000
