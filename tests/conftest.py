import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))

from Torx_Coder import core
from Torx_Coder.core import AgentConfig
from Torx_Coder.workspace import Workspace

# Valores usados pelos testes no .env temporário. O Torx-Code não tem padrão no
# código: sem estas variáveis a aplicação não inicia, então a suíte sempre roda
# com um .env completo (e `write_env` permite sobrescrever o que cada teste
# precisa).
ENV_VALUES = {
    "LLM_PROVIDER": "ollama",
    "OLLAMA_BASE_URL": "http://localhost:11434",
    "LLM_MODEL": "Torx.ai:latest",
    "CHATBOT_NAME": "Torx",
    "AGENT_MODEL": "Torx-Coder:latest",
    "AGENT_NAME": "Torx-Coder",
    "AGENT_SYSTEM_PROMPT_CHATBOT": "prompt do chatbot",
    "TEMPERATURE": "0.7",
    "MAX_TOKENS": "2048",
    "OLLAMA_NUM_CTX": "32167",
    "OLLAMA_NUM_PREDICT": "8162",
    "MAX_ITERATIONS": "50",
    "CHAT_NUM_CTX": "2048",
    "CHAT_MAX_CONTEXT_CHARS": "4608",
    "CHAT_MAX_RETRIES": "2",
    "CHAT_RETRY_BACKOFF": "1.0",
}


def write_env(path, **overrides):
    """Escreve um .env completo; `None` remove a variável do arquivo."""

    values = {**ENV_VALUES, **overrides}
    lines = [
        f"{key}={value}"
        for key, value in values.items()
        if value is not None
    ]
    path = Path(path)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def make_config(**overrides):
    values = {
        "provider": "ollama",
        "model": "qwen2.5",
        "name": "Torx-Coder",
        "base_url": "http://localhost:11434",
        "temperature": 0.2,
        "num_ctx": 4096,
        "num_predict": 2048,
        "max_iterations": 2,
    }
    values.update(overrides)
    return AgentConfig(**values)


@pytest.fixture(autouse=True)
def torx_env(tmp_path_factory, monkeypatch):
    """Aponta o Torx-Code para um .env completo e temporário."""

    env_path = tmp_path_factory.mktemp("torx-env") / ".env"
    write_env(env_path)
    monkeypatch.setattr(core, "ENV_PATH", env_path)
    return env_path


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    workspace = Workspace()
    workspace.root = tmp_path.resolve()
    return workspace


@pytest.fixture
def workspace_root(tmp_path):
    return tmp_path.resolve()
