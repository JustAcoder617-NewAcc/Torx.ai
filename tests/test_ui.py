import asyncio

import pytest
from conftest import write_env
from textual.widgets import Input, Static

from Torx_Coder import core
from Torx_Coder.core import AgentEvent
from Torx_Coder.torx_coder import TorxApp


def test_clear_chat_is_blocked_while_busy(monkeypatch):
    app = TorxApp()
    app.busy = True
    app.agent.messages.append({"role": "user", "content": "tarefa em andamento"})

    logs = []
    monkeypatch.setattr(
        app,
        "write_log",
        lambda author, message, style="white": logs.append((author, message)),
    )

    asyncio.run(app.action_clear_chat())

    assert len(app.agent.messages) == 1
    assert any("Aguarde" in message for _, message in logs)


def test_agent_event_is_ignored_when_app_is_not_running():
    app = TorxApp()
    app.on_agent_event(AgentEvent(kind="tool_start", message="list_files()"))
    assert not app.is_running


def test_log_agent_event_formats_event_and_updates_status(monkeypatch):
    app = TorxApp()
    logs = []
    statuses = []

    monkeypatch.setattr(
        app,
        "write_log",
        lambda author, message, style="white": logs.append((author, message, style)),
    )
    monkeypatch.setattr(
        app,
        "set_status",
        lambda message, color="green": statuses.append((message, color)),
    )

    app.log_agent_event(AgentEvent(kind="tool_start", message="list_files()"))

    assert logs == [("TOOL", "list_files()", "bold yellow")]
    assert statuses == [("TORX IS WORKING...", "cyan")]


def test_agent_does_not_use_a_system_prompt_from_the_env(torx_env):
    """O system prompt vem do Modelfile do modelo, não do .env."""

    write_env(torx_env, AGENT_SYSTEM_PROMPT="prompt do projeto")

    app = TorxApp()

    assert app.agent.messages == []
    assert not hasattr(app, "system_prompt")


def test_invalid_temperature_raises_friendly_error(torx_env):
    write_env(torx_env, TEMPERATURE="abc")

    with pytest.raises(ValueError, match="TEMPERATURE"):
        TorxApp()


def test_out_of_range_temperature_is_rejected(torx_env):
    write_env(torx_env, TEMPERATURE="3")

    with pytest.raises(ValueError, match="entre 0 e 2"):
        TorxApp()


def test_format_file_list_hides_sensitive_files_and_ignores_ancestors(
    tmp_path, monkeypatch
):
    project = tmp_path / "venv" / "projeto"
    project.mkdir(parents=True)
    (project / "app.py").write_text("x = 1\n")
    (project / ".env").write_text("SECRET=1\n")
    (project / "sub").mkdir()
    (project / "sub" / "mod.py").write_text("y = 1\n")
    monkeypatch.chdir(project)

    app = TorxApp()
    listing = app.format_file_list()

    assert "app.py" in listing
    assert "sub/mod.py" in listing
    assert ".env" not in listing


def test_format_file_list_reports_truncation(tmp_path, monkeypatch):
    project = tmp_path / "projeto"
    project.mkdir()
    for name in ("a.py", "b.py", "c.py"):
        (project / name).write_text("")
    monkeypatch.chdir(project)

    app = TorxApp()
    monkeypatch.setattr(app, "MAX_FILE_LIST_ENTRIES", 2)

    listing = app.format_file_list()

    assert "... e 1 outros arquivos" in listing


def test_agent_events_keep_order_and_final_status(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = TorxApp()
    logs = []
    statuses = []

    monkeypatch.setattr(
        app,
        "write_log",
        lambda author, message, style="white": logs.append((author, message)),
    )
    # A resposta final sem streaming é renderizada como Markdown.
    monkeypatch.setattr(
        app,
        "write_markdown_response",
        lambda message, classes="response-md": logs.append(
            ("TORX", message)
        ),
    )
    monkeypatch.setattr(
        app,
        "set_status",
        lambda message, color="green": statuses.append(message),
    )

    def fake_chat(prompt):
        on_event = app.agent.on_event
        on_event(AgentEvent(kind="thinking", message="Iteração 1/2"))
        on_event(AgentEvent(kind="tool_end", message="list_files -> a.py"))
        return "Resposta final"

    app.agent.chat = fake_chat

    async def scenario():
        async with app.run_test() as pilot:
            await pilot.pause()
            logs.clear()
            statuses.clear()

            prompt = app.query_one("#prompt", Input)
            prompt.value = "oi"
            await pilot.press("enter")

            for _ in range(200):
                await asyncio.sleep(0.01)
                if not app.busy and any(
                    message == "Resposta final" for _, message in logs
                ):
                    break

            await asyncio.sleep(0.02)

    asyncio.run(scenario())

    messages = [message for _, message in logs]

    assert messages.index("Iteração 1/2") < messages.index(
        "list_files -> a.py"
    ) < messages.index("Resposta final")
    assert statuses[-1] == "TASK COMPLETED"


def test_thinking_block_is_separated_from_the_answer(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = TorxApp()

    def rendered_texts():
        texts = []

        for child in app.query_one("#chat-log").children:
            if not isinstance(child, Static):
                continue

            plain = getattr(child.content, "plain", None)

            if isinstance(plain, str):
                texts.append(plain)

        return texts

    async def scenario():
        async with app.run_test() as pilot:
            await pilot.pause()

            app.handle_thinking_delta("pensando")
            app.handle_assistant_delta("resposta")

            for _ in range(50):
                await asyncio.sleep(0.01)
                if any("────" in text for text in rendered_texts()):
                    break

            return rendered_texts()

    texts = asyncio.run(scenario())

    assert any("TORX >" in text and "────" in text for text in texts)


def test_missing_env_file_is_a_configuration_error(monkeypatch, tmp_path):
    monkeypatch.setattr(core, "ENV_PATH", tmp_path / "ausente.env")

    with pytest.raises(core.ConfigError, match="não encontrado"):
        TorxApp()


def test_empty_configuration_value_is_rejected(torx_env):
    write_env(torx_env, AGENT_MODEL="")

    with pytest.raises(core.ConfigError, match="AGENT_MODEL"):
        TorxApp()


def test_configuration_comes_from_the_env_file(torx_env):
    write_env(
        torx_env,
        AGENT_MODEL="modelo-do-env:1b",
        AGENT_NAME="Agente do Env",
        MAX_ITERATIONS="7",
        TEMPERATURE="0.3",
        OLLAMA_NUM_CTX="8192",
        OLLAMA_NUM_PREDICT="1024",
    )

    app = TorxApp()

    assert app.model == "modelo-do-env:1b"
    assert app.agent_name == "Agente do Env"
    assert app.max_iterations == 7
    assert app.temperature == 0.3
    assert app.agent.num_ctx == 8192
    assert app.agent.num_predict == 1024


def test_each_model_response_gets_its_own_block(tmp_path, monkeypatch):
    """Uma ferramenta encerra o bloco: a resposta seguinte não pode colar nele."""

    monkeypatch.chdir(tmp_path)
    app = TorxApp()

    def rendered_blocks():
        blocks = []

        for child in app.query_one("#chat-log").children:
            source = getattr(child, "source", None)

            if isinstance(source, str):
                blocks.append(source)

        return blocks

    def fake_chat(prompt):
        on_event = app.agent.on_event
        on_event(AgentEvent(kind="thinking_delta", message="pensando"))
        on_event(AgentEvent(kind="assistant_delta", message="Primeira parte."))
        on_event(AgentEvent(kind="tool_start", message="list_files()"))
        on_event(AgentEvent(kind="tool_end", message="list_files -> a.py"))
        on_event(AgentEvent(kind="assistant_delta", message="Segunda parte."))
        return "Segunda parte."

    app.agent.chat = fake_chat

    async def scenario():
        async with app.run_test() as pilot:
            await pilot.pause()

            prompt = app.query_one("#prompt", Input)
            prompt.value = "oi"
            await pilot.press("enter")

            for _ in range(300):
                await asyncio.sleep(0.01)
                if not app.busy:
                    break

            await asyncio.sleep(0.05)
            return rendered_blocks()

    blocks = asyncio.run(scenario())

    assert "Primeira parte." in blocks
    assert "Segunda parte." in blocks
    assert "Primeira parte.Segunda parte." not in blocks


def test_thinking_blocks_are_not_merged_across_tool_calls(tmp_path, monkeypatch):
    """Sem fechar o bloco de thinking na ferramenta, os dois raciocínios colam."""

    monkeypatch.chdir(tmp_path)
    app = TorxApp()

    def rendered_blocks():
        blocks = []

        for child in app.query_one("#chat-log").children:
            source = getattr(child, "source", None)

            if isinstance(source, str):
                blocks.append(source)

        return blocks

    def fake_chat(prompt):
        on_event = app.agent.on_event
        on_event(AgentEvent(kind="thinking_delta", message="raciocinio 1"))
        on_event(AgentEvent(kind="tool_start", message="list_files()"))
        on_event(AgentEvent(kind="tool_end", message="list_files -> a.py"))
        on_event(AgentEvent(kind="thinking_delta", message="raciocinio 2"))
        on_event(AgentEvent(kind="assistant_delta", message="Resposta final."))
        return "Resposta final."

    app.agent.chat = fake_chat

    async def scenario():
        async with app.run_test() as pilot:
            await pilot.pause()

            prompt = app.query_one("#prompt", Input)
            prompt.value = "oi"
            await pilot.press("enter")

            for _ in range(300):
                await asyncio.sleep(0.01)
                if not app.busy:
                    break

            await asyncio.sleep(0.05)
            return rendered_blocks()

    blocks = asyncio.run(scenario())

    assert "raciocinio 1" in blocks
    assert "raciocinio 2" in blocks
    assert "raciocinio 1raciocinio 2" not in blocks
    assert "Resposta final." in blocks
