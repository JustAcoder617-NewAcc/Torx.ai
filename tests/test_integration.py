"""Cross-module integration tests for the Torx.ai ecosystem.

These tests exercise the seams between components that the per-module unit
tests do not cover:

* the C launcher (Run.c / TorxApp) and the Python entry points it dispatches to;
* the shared configuration contract between Torx-Chat and Torx-Code;
* consistency between the Modelfiles, the README and the application defaults.

No real Ollama instance or model download is required: the launcher is driven
with a fake ``python3`` on PATH and the applications are constructed from a
controlled environment. The launcher is also run once against the interpreter
that executes the suite, to prove the C binary reaches the real entry points.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import write_env
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent

RUN_C = ROOT / "Run.c"
TORXAPP_BIN = ROOT / "TorxApp"
CHAT_SCRIPT = ROOT / "Torx_Chat" / "torx_chat.py"
CODER_MODULE = ROOT / "Torx_Coder" / "torx_coder.py"
CHAT_MODELFILE = ROOT / "Torx_Configs" / "Torx_Configs"
CODER_MODELFILE = ROOT / "Torx_Configs" / "Torx_Coder_Configs"
README = ROOT / "README.md"
ENV_EXAMPLE = ROOT / ".env.example"

# Command strings the launcher must dispatch to, matching the README.
CHAT_COMMAND = "python3 Torx_Chat/torx_chat.py"
CODER_COMMAND = "python3 -m Torx_Coder.torx_coder"

GCC = shutil.which("gcc")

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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _clear_config_env(monkeypatch):
    for name in CONFIG_VARS:
        monkeypatch.delenv(name, raising=False)


def _chat_env(monkeypatch, **overrides):
    _clear_config_env(monkeypatch)
    env = {
        "LLM_MODEL": "qwen2.5:3b",
        "AGENT_SYSTEM_PROMPT_CHATBOT": "prompt",
    }
    env.update(overrides)
    for key, value in env.items():
        monkeypatch.setenv(key, value)


def _modelfile_from(path):
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.upper().startswith("FROM "):
            return line.split(None, 1)[1].strip()
    raise AssertionError(f"{path} has no FROM instruction")


def _read_source_env_names():
    from Torx_Coder import core

    pattern = re.compile(
        r'(?:get_env|get_int_env|get_float_env|getenv)\(\s*"([A-Z0-9_]+)"'
    )
    names = set()
    for match in pattern.finditer(CHAT_SCRIPT.read_text(encoding="utf-8")):
        names.add(match.group(1))
    # O Torx-Code lê as variáveis pelo mapa de campos do AgentConfig.
    names.update(core.REQUIRED_ENV_VARS)
    return names


@pytest.fixture
def launcher(tmp_path):
    if GCC is None:
        pytest.skip("gcc indisponível para compilar Run.c")
    binary = tmp_path / "TorxApp"
    subprocess.run(
        [GCC, "-O2", "-o", str(binary), str(RUN_C)],
        check=True,
        capture_output=True,
    )
    return binary


def _fake_python(tmp_path, exit_code=0):
    bindir = tmp_path / "bin"
    bindir.mkdir(parents=True)
    log = tmp_path / "argv.log"
    script = bindir / "python3"
    script.write_text(
        "#!/bin/sh\n"
        f'printf "%s\\n" "$*" >> "{log}"\n'
        f"exit {exit_code}\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    return bindir, log


def _run_launcher(launcher, args, path_prefix, stdin=None, system_path=True):
    env = dict(os.environ)
    if system_path:
        env["PATH"] = f"{path_prefix}:/usr/bin:/bin"
    else:
        # Only the given directory: guarantees no python3 is reachable, since
        # system() launches /bin/sh by absolute path and does not need PATH.
        env["PATH"] = str(path_prefix)
    return subprocess.run(
        [str(launcher), *args],
        input=stdin,
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


# ---------------------------------------------------------------------------
# Launcher (Run.c) <-> Python entry points
# ---------------------------------------------------------------------------

def test_launcher_dispatches_torx_chat(launcher, tmp_path):
    bindir, log = _fake_python(tmp_path)
    result = _run_launcher(launcher, ["1"], bindir)

    assert result.returncode == 0
    assert log.read_text(encoding="utf-8").strip() == "Torx_Chat/torx_chat.py"


def test_launcher_dispatches_torx_coder(launcher, tmp_path):
    bindir, log = _fake_python(tmp_path)
    result = _run_launcher(launcher, ["2"], bindir)

    assert result.returncode == 0
    assert log.read_text(encoding="utf-8").strip() == "-m Torx_Coder.torx_coder"


def test_launcher_propagates_child_exit_code(launcher, tmp_path):
    bindir, _ = _fake_python(tmp_path, exit_code=7)
    result = _run_launcher(launcher, ["1"], bindir)

    assert result.returncode == 7


def test_launcher_rejects_invalid_option(launcher, tmp_path):
    bindir, log = _fake_python(tmp_path)
    result = _run_launcher(launcher, ["3"], bindir)

    assert result.returncode == 1
    assert "Opção inválida" in result.stderr
    assert not log.exists()


def test_launcher_menu_reads_choice_from_stdin(launcher, tmp_path):
    bindir, log = _fake_python(tmp_path)
    result = _run_launcher(launcher, [], bindir, stdin="2\n")

    assert result.returncode == 0
    assert log.read_text(encoding="utf-8").strip() == "-m Torx_Coder.torx_coder"


def test_launcher_reports_missing_python(launcher, tmp_path):
    empty = tmp_path / "empty-path"
    empty.mkdir()
    result = _run_launcher(launcher, ["1"], empty, system_path=False)

    assert result.returncode == 127


def test_committed_torxapp_is_linux_elf():
    assert TORXAPP_BIN.is_file()
    header = TORXAPP_BIN.read_bytes()[:4]
    assert header == b"\x7fELF"
    assert os.access(TORXAPP_BIN, os.X_OK)


def test_committed_torxapp_embeds_the_launcher_commands():
    blob = TORXAPP_BIN.read_bytes()
    assert b"Torx_Chat/torx_chat.py" in blob
    assert b"-m Torx_Coder.torx_coder" in blob


# O binário versionado precisa ser reconstruído a cada mudança em Run.c:
# `gcc -O2 -o TorxApp Run.c`. Os testes abaixo comparam o binário commitado com
# o comportamento do fonte, então uma recompilação esquecida quebra o CI.
def test_committed_torxapp_propagates_child_exit_code(tmp_path):
    bindir, _ = _fake_python(tmp_path, exit_code=7)
    result = _run_launcher(TORXAPP_BIN, ["1"], bindir)

    assert result.returncode == 7


def test_committed_torxapp_reports_missing_python(tmp_path):
    empty = tmp_path / "empty-path"
    empty.mkdir()
    result = _run_launcher(TORXAPP_BIN, ["1"], empty, system_path=False)

    assert result.returncode == 127


def test_committed_torxapp_matches_the_source_build(launcher, tmp_path):
    """O binário versionado não pode ficar atrás do fonte em Run.c."""
    cases = [
        (["1"], 0),
        (["2"], 0),
        (["3"], 1),
    ]

    for args, expected in cases:
        bindir, _ = _fake_python(tmp_path / f"committed-{args[0]}")
        committed = _run_launcher(TORXAPP_BIN, args, bindir)

        bindir, _ = _fake_python(tmp_path / f"source-{args[0]}")
        rebuilt = _run_launcher(launcher, args, bindir)

        assert committed.returncode == expected
        assert committed.returncode == rebuilt.returncode
        assert committed.stdout == rebuilt.stdout

    bindir, _ = _fake_python(tmp_path / "committed-exit", exit_code=7)
    committed = _run_launcher(TORXAPP_BIN, ["2"], bindir)

    bindir, _ = _fake_python(tmp_path / "source-exit", exit_code=7)
    rebuilt = _run_launcher(launcher, ["2"], bindir)

    assert committed.returncode == 7
    assert committed.returncode == rebuilt.returncode

    bindir, log_committed = _fake_python(tmp_path / "committed-menu")
    committed = _run_launcher(TORXAPP_BIN, [], bindir, stdin="2\n")

    bindir, log_rebuilt = _fake_python(tmp_path / "source-menu")
    rebuilt = _run_launcher(launcher, [], bindir, stdin="2\n")

    assert committed.returncode == rebuilt.returncode == 0
    assert committed.stdout == rebuilt.stdout
    assert "Diga o que quer fazer" in committed.stdout
    assert log_committed.read_text(encoding="utf-8") == log_rebuilt.read_text(
        encoding="utf-8"
    )


def test_launcher_targets_exist_in_the_repository():
    assert CHAT_SCRIPT.is_file()
    assert CODER_MODULE.is_file()
    # ``python3 -m Torx_Coder.torx_coder`` needs the package to be importable.
    assert (ROOT / "Torx_Coder" / "__init__.py").is_file()


def test_launcher_targets_expose_a_main_entry_point():
    from Torx_Chat import torx_chat
    from Torx_Coder import torx_coder

    assert callable(torx_chat.main)
    assert callable(torx_coder.main)


def test_run_c_matches_documented_commands():
    source = RUN_C.read_text(encoding="utf-8")
    assert CHAT_COMMAND in source
    assert CODER_COMMAND in source

    readme = README.read_text(encoding="utf-8")
    assert CHAT_COMMAND in readme
    assert CODER_COMMAND in readme


# ---------------------------------------------------------------------------
# Shared configuration contract between Torx-Chat and Torx-Code
# ---------------------------------------------------------------------------

def test_both_apps_resolve_the_root_env_file(torx_env):
    from Torx_Chat import torx_chat
    from Torx_Coder import core, torx_coder

    assert torx_chat.ENV_PATH == ROOT / ".env"
    # O Torx-Code resolve o .env por `core.ENV_PATH` (a suíte aponta para um
    # arquivo temporário) e não tem fallback para `Torx_Coder/.env`.
    assert core.ENV_PATH == torx_env
    assert not hasattr(torx_coder, "ENV_PATH")
    assert torx_coder.load_config is core.load_config


def test_both_apps_share_the_default_base_url(monkeypatch):
    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder.torx_coder import TorxApp

    _chat_env(monkeypatch)

    assert TorxChatApp().base_url == "http://localhost:11434"
    assert TorxApp().base_url == "http://localhost:11434"


def test_both_apps_strip_trailing_slash_from_base_url(monkeypatch, torx_env):
    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder.torx_coder import TorxApp

    _chat_env(monkeypatch, OLLAMA_BASE_URL="http://host:1234/")
    write_env(torx_env, OLLAMA_BASE_URL="http://host:1234/")

    assert TorxChatApp().base_url == "http://host:1234"
    assert TorxApp().base_url == "http://host:1234"


def test_both_apps_read_the_shared_temperature(monkeypatch, torx_env):
    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder.torx_coder import TorxApp

    _chat_env(monkeypatch, TEMPERATURE="0.5")
    write_env(torx_env, TEMPERATURE="0.5")

    assert TorxChatApp().temperature == 0.5
    assert TorxApp().temperature == 0.5


def test_both_apps_reject_non_ollama_provider(monkeypatch, torx_env):
    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder.torx_coder import TorxApp

    _chat_env(monkeypatch, LLM_PROVIDER="openai")
    write_env(torx_env, LLM_PROVIDER="openai")

    with pytest.raises(RuntimeError):
        TorxChatApp()
    with pytest.raises(RuntimeError):
        TorxApp()


def test_each_app_resolves_its_own_model_variable(monkeypatch, torx_env):
    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder.torx_coder import TorxApp

    _chat_env(monkeypatch, LLM_MODEL="chat-model:1b", AGENT_MODEL="coder-model:2b")
    write_env(torx_env, LLM_MODEL="chat-model:1b", AGENT_MODEL="coder-model:2b")

    assert TorxChatApp().model == "chat-model:1b"
    assert TorxApp().model == "coder-model:2b"


# ---------------------------------------------------------------------------
# Modelfile / README / default consistency
# ---------------------------------------------------------------------------

def test_modelfile_base_models_match_the_technology_matrix():
    assert _modelfile_from(CHAT_MODELFILE) == "qwen2.5:3b"
    # O Modelfile do agente é criado sobre o lfm3; as interfaces usam
    # qwen2.5-coder:3b como padrão quando AGENT_MODEL não é definido.
    assert _modelfile_from(CODER_MODELFILE) == "lfm3"


def test_coder_has_no_default_model_in_the_code(monkeypatch, tmp_path):
    from Torx_Coder import core
    from Torx_Coder.torx_coder import TorxApp

    monkeypatch.setattr(core, "ENV_PATH", tmp_path / "ausente.env")

    with pytest.raises(core.ConfigError, match="não encontrado"):
        TorxApp()

    readme = README.read_text(encoding="utf-8")
    assert _modelfile_from(CODER_MODELFILE) in readme
    assert "AGENT_MODEL" in readme


def test_readme_documents_every_configuration_variable():
    readme = README.read_text(encoding="utf-8")
    names = _read_source_env_names()

    assert names, "nenhuma variável de configuração encontrada no código"
    undocumented = sorted(name for name in names if name not in readme)
    assert undocumented == []


def test_readme_only_documents_variables_the_code_reads():
    names = _read_source_env_names()
    documented = {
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
        "OLLAMA_NUM_CTX",
        "OLLAMA_NUM_PREDICT",
        "MAX_ITERATIONS",
    }

    # Every documented variable is actually consumed by the applications.
    assert documented <= names


# ---------------------------------------------------------------------------
# Launcher <-> interpretador real e apps reais
# ---------------------------------------------------------------------------

def _interpreter_path_prefix():
    """Diretório do interpretador atual: garante um ``python3`` no PATH.

    ``sys.executable`` não é resolvido de propósito: em um virtualenv ele é um
    link simbólico, e resolver apontaria para o interpretador do sistema, sem
    as dependências do projeto.
    """

    return str(Path(sys.executable).parent)


def _copied_app_tree(tmp_path):
    """Copia as aplicações para um diretório limpo, sem ``.env``."""

    for name in ("Torx_Chat", "Torx_Coder"):
        shutil.copytree(
            ROOT / name,
            tmp_path / name,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )


def _real_app_env(extra=None):
    env = dict(os.environ)
    for name in CONFIG_VARS:
        env.pop(name, None)

    env.update(extra or {})
    env["PATH"] = f"{_interpreter_path_prefix()}:/usr/bin:/bin"
    return env


@pytest.mark.parametrize("choice", ["1", "2"])
def test_launcher_reaches_the_real_applications(launcher, tmp_path, choice):
    """O binário precisa chegar aos entry points reais e propagar a saída.

    Sem ``.env`` e com um provedor inválido, cada aplicação encerra com código 1
    e a mensagem de erro de configuração. O teste falha se o interpretador não
    encontrar o script/módulo, se a cadeia de imports (Textual, Rich, requests,
    dotenv) estiver quebrada ou se o código de saída se perder no launcher.
    """

    app_root = tmp_path / "app"
    app_root.mkdir()
    _copied_app_tree(app_root)
    write_env(app_root / ".env", LLM_PROVIDER="openai")

    binary = app_root / "TorxApp"
    shutil.copy2(launcher, binary)

    result = subprocess.run(
        [str(binary), choice],
        text=True,
        capture_output=True,
        env=_real_app_env({"LLM_PROVIDER": "openai"}),
        cwd=str(app_root),
        check=False,
    )

    assert result.returncode == 1
    assert "Erro de configuração" in result.stderr
    assert "Provedor não suportado: openai" in result.stderr
    assert "No module named" not in result.stderr


@pytest.mark.parametrize("choice", ["1", "2"])
def test_launcher_reports_a_missing_env_file(launcher, tmp_path, choice):
    """Sem `.env`, as duas aplicações precisam falhar com erro de configuração."""

    app_root = tmp_path / "app"
    app_root.mkdir()
    _copied_app_tree(app_root)

    binary = app_root / "TorxApp"
    shutil.copy2(launcher, binary)

    result = subprocess.run(
        [str(binary), choice],
        text=True,
        capture_output=True,
        env=_real_app_env(),
        cwd=str(app_root),
        check=False,
    )

    assert result.returncode == 1
    assert "Erro de configuração" in result.stderr
    assert "No module named" not in result.stderr


# ---------------------------------------------------------------------------
# .env.example <-> código <-> Modelfiles
# ---------------------------------------------------------------------------

def _env_example_values():
    values = dotenv_values(ENV_EXAMPLE)
    return {key: value for key, value in values.items() if key}


# Alias histórico aceito pelo Torx-Chat e coberto pelo README, mas omitido do
# exemplo para não confundir quem copia o arquivo.
LEGACY_ALIASES = {"AGENT_SYSTEM_PROMPT_CHABOT"}


def test_env_example_lists_every_variable_the_code_reads():
    names = _read_source_env_names() - LEGACY_ALIASES

    assert names, "nenhuma variável de configuração encontrada no código"
    assert sorted(names - set(_env_example_values())) == []


def test_env_example_has_no_unused_variable():
    names = _read_source_env_names()

    unused = sorted(set(_env_example_values()) - names)

    assert unused == []


def test_readme_documents_every_variable_of_the_example_file():
    readme = README.read_text(encoding="utf-8")

    missing = sorted(
        key for key in _env_example_values() if key not in readme
    )

    assert missing == []


def test_env_example_models_match_the_models_built_in_the_readme():
    values = _env_example_values()
    readme = README.read_text(encoding="utf-8")

    # O exemplo aponta para os modelos Torx criados a partir dos Modelfiles.
    assert values["LLM_MODEL"] == "Torx.ai:latest"
    assert values["AGENT_MODEL"] == "Torx-Coder:latest"
    assert _modelfile_from(CHAT_MODELFILE) in readme
    assert _modelfile_from(CODER_MODELFILE) in readme


def test_env_example_configures_both_apps(monkeypatch, tmp_path):
    """O arquivo de exemplo precisa iniciar as duas aplicações sem ajustes."""

    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder import core
    from Torx_Coder.torx_coder import TorxApp

    values = _env_example_values()

    for name in CONFIG_VARS:
        monkeypatch.delenv(name, raising=False)

    for key, value in values.items():
        monkeypatch.setenv(key, value)

    env_path = tmp_path / ".env"
    env_path.write_text(ENV_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(core, "ENV_PATH", env_path)
    monkeypatch.chdir(tmp_path)

    chat = TorxChatApp()
    coder = TorxApp()

    assert chat.model == values["LLM_MODEL"]
    assert coder.model == values["AGENT_MODEL"]
    assert coder.agent_name == values["AGENT_NAME"]
    assert chat.base_url == coder.base_url == values["OLLAMA_BASE_URL"]
    assert chat.temperature == coder.temperature == float(values["TEMPERATURE"])
    assert chat.max_tokens == int(values["MAX_TOKENS"])
    assert coder.max_iterations == int(values["MAX_ITERATIONS"])
    assert chat.chatbot_name == values["CHATBOT_NAME"]
    assert chat.system_prompt == values["AGENT_SYSTEM_PROMPT_CHATBOT"]
    assert chat.num_ctx == int(values["CHAT_NUM_CTX"])
    assert chat.max_context_chars == int(values["CHAT_MAX_CONTEXT_CHARS"])
    assert coder.agent.num_ctx == int(values["OLLAMA_NUM_CTX"])
    assert coder.agent.num_predict == int(values["OLLAMA_NUM_PREDICT"])
    # O Torx-Code não usa system prompt próprio: usa o do Modelfile.
    assert coder.agent.messages == []


# ---------------------------------------------------------------------------
# Janela de contexto: código <-> Modelfiles <-> .env.example
# ---------------------------------------------------------------------------

def _modelfile_num_ctx(path):
    found = None

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        parts = raw_line.strip().split()

        if (
            len(parts) == 3
            and parts[0].upper() == "PARAMETER"
            and parts[1].lower() == "num_ctx"
        ):
            found = int(parts[2])

    return found


def test_chat_num_ctx_default_matches_the_shipped_modelfile():
    """O num_ctx padrão do Torx-Chat precisa acompanhar o seu Modelfile.

    Antes esse valor era sincronizado à mão: quando o Modelfile mudava, o app
    continuava pedindo a janela antiga e o Ollama apara o prompt em silêncio.
    """

    from Torx_Chat.torx_chat import TorxChatApp

    assert _modelfile_num_ctx(CHAT_MODELFILE) == TorxChatApp.NUM_CTX


def test_agent_num_ctx_comes_from_the_env_file(torx_env):
    """No Torx-Code não existe padrão no código: a janela vem do .env."""

    from Torx_Coder.torx_coder import TorxApp

    write_env(torx_env, OLLAMA_NUM_CTX="8192")

    assert TorxApp().agent.num_ctx == 8192


def test_context_budgets_stay_inside_the_requested_window(torx_env):
    """O orçamento de histórico não pode passar da janela pedida ao Ollama."""

    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder.torx_coder import TorxApp

    window_chars = TorxChatApp.NUM_CTX * TorxChatApp.CHARS_PER_TOKEN
    assert TorxChatApp.MAX_CONTEXT_CHARS < window_chars

    agent = TorxApp().agent
    assert agent.max_context_chars < agent.num_ctx * agent.CHARS_PER_TOKEN


def test_env_example_num_ctx_matches_the_application_defaults():
    values = _env_example_values()

    from Torx_Chat.torx_chat import TorxChatApp

    assert int(values["CHAT_NUM_CTX"]) == TorxChatApp.NUM_CTX
    assert int(values["CHAT_MAX_CONTEXT_CHARS"]) == TorxChatApp.MAX_CONTEXT_CHARS
    assert int(values["OLLAMA_NUM_CTX"]) > 0
    assert int(values["OLLAMA_NUM_PREDICT"]) >= -1


# ---------------------------------------------------------------------------
# Launcher: sinais e entrada padrão
# ---------------------------------------------------------------------------

def test_launcher_maps_a_killed_child_to_128_plus_signal(launcher, tmp_path):
    """O filho morto por sinal precisa virar 128+n, nunca 0."""

    bindir = tmp_path / "bin"
    bindir.mkdir()
    script = bindir / "python3"
    script.write_text("#!/bin/sh\nkill -TERM $$\n", encoding="utf-8")
    script.chmod(0o755)

    result = _run_launcher(launcher, ["2"], bindir)

    assert result.returncode == 128 + 15


def test_launcher_rejects_an_empty_menu_input(launcher, tmp_path):
    bindir, log = _fake_python(tmp_path)
    result = _run_launcher(launcher, [], bindir, stdin="")

    assert result.returncode == 1
    assert "Opção inválida" in result.stderr
    assert not log.exists()
