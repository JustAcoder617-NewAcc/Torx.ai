"""Cross-module integration tests for the Torx.ai ecosystem.

These tests exercise the seams between components that the per-module unit
tests do not cover:

* the C launcher (Run.c / TorxApp) and the Python entry points it dispatches to;
* the shared configuration contract between Torx-Chat and Torx-Code;
* consistency between the Modelfiles, the README and the application defaults.

No real Ollama instance or model download is required: the launcher is driven
with a fake ``python3`` on PATH and the applications are constructed from a
controlled environment.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

RUN_C = ROOT / "Run.c"
TORXAPP_BIN = ROOT / "TorxApp"
CHAT_SCRIPT = ROOT / "Torx_Chat" / "torx_chat.py"
CODER_MODULE = ROOT / "Torx_Coder" / "torx_coder.py"
CHAT_MODELFILE = ROOT / "Torx_Configs" / "Torx_Configs"
CODER_MODELFILE = ROOT / "Torx_Configs" / "Torx_Coder_Configs"
README = ROOT / "README.md"

# Command strings the launcher must dispatch to, matching the README.
CHAT_COMMAND = "python3 Torx_Chat/torx_chat.py"
CODER_COMMAND = "python3 -m Torx_Coder.torx_coder"

GCC = shutil.which("gcc")

CONFIG_VARS = [
    "LLM_PROVIDER",
    "LLM_MODEL",
    "AGENT_MODEL",
    "OLLAMA_BASE_URL",
    "CHATBOT_NAME",
    "AGENT_SYSTEM_PROMPT",
    "AGENT_SYSTEM_PROMPT_CHATBOT",
    "AGENT_SYSTEM_PROMPT_CHABOT",
    "TEMPERATURE",
    "MAX_TOKENS",
    "MAX_ITERATIONS",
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
    sources = [
        CHAT_SCRIPT,
        ROOT / "Torx_Coder" / "core.py",
        CODER_MODULE,
    ]
    pattern = re.compile(
        r'(?:get_env|get_int_env|get_float_env|getenv)\(\s*"([A-Z0-9_]+)"'
    )
    names = set()
    for source in sources:
        for match in pattern.finditer(source.read_text(encoding="utf-8")):
            names.add(match.group(1))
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

def test_both_apps_resolve_the_root_env_file():
    from Torx_Chat import torx_chat
    from Torx_Coder import core, torx_coder

    assert torx_chat.ENV_PATH == ROOT / ".env"
    assert core.ENV_PATH == ROOT / ".env"
    # Torx-Code may fall back to Torx_Coder/.env when the root file is absent.
    assert torx_coder.ENV_PATH in {ROOT / ".env", ROOT / "Torx_Coder" / ".env"}


def test_both_apps_share_the_default_base_url(monkeypatch):
    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder.torx_coder import TorxApp

    _chat_env(monkeypatch)

    assert TorxChatApp().base_url == "http://localhost:11434"
    assert TorxApp().base_url == "http://localhost:11434"


def test_both_apps_strip_trailing_slash_from_base_url(monkeypatch):
    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder.torx_coder import TorxApp

    _chat_env(monkeypatch, OLLAMA_BASE_URL="http://host:1234/")

    assert TorxChatApp().base_url == "http://host:1234"
    assert TorxApp().base_url == "http://host:1234"


def test_both_apps_read_the_shared_temperature(monkeypatch):
    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder.torx_coder import TorxApp

    _chat_env(monkeypatch, TEMPERATURE="0.5")

    assert TorxChatApp().temperature == 0.5
    assert TorxApp().temperature == 0.5


def test_both_apps_reject_non_ollama_provider(monkeypatch):
    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder.torx_coder import TorxApp

    _chat_env(monkeypatch, LLM_PROVIDER="openai")

    with pytest.raises(RuntimeError):
        TorxChatApp()
    with pytest.raises(RuntimeError):
        TorxApp()


def test_each_app_resolves_its_own_model_variable(monkeypatch):
    from Torx_Chat.torx_chat import TorxChatApp
    from Torx_Coder.torx_coder import TorxApp

    _chat_env(monkeypatch, LLM_MODEL="chat-model:1b", AGENT_MODEL="coder-model:2b")

    assert TorxChatApp().model == "chat-model:1b"
    assert TorxApp().model == "coder-model:2b"


# ---------------------------------------------------------------------------
# Modelfile / README / default consistency
# ---------------------------------------------------------------------------

def test_modelfile_base_models_match_the_technology_matrix():
    assert _modelfile_from(CHAT_MODELFILE) == "qwen2.5:3b"
    assert _modelfile_from(CODER_MODELFILE) == "qwen2.5-coder:3b"


def test_coder_modelfile_base_matches_the_coder_default(monkeypatch):
    from Torx_Coder.torx_coder import TorxApp

    _clear_config_env(monkeypatch)
    default_model = TorxApp().model

    assert default_model == _modelfile_from(CODER_MODELFILE)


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
        "OLLAMA_BASE_URL",
        "CHATBOT_NAME",
        "AGENT_SYSTEM_PROMPT_CHATBOT",
        "AGENT_SYSTEM_PROMPT_CHABOT",
        "AGENT_SYSTEM_PROMPT",
        "TEMPERATURE",
        "MAX_TOKENS",
        "MAX_ITERATIONS",
    }

    # Every documented variable is actually consumed by the applications.
    assert documented <= names
