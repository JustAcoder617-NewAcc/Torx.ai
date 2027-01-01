"""Contratos de integracao entre Torx-Chat, Torx-Code, TorxApp e Torx_Configs.

Os casos deste arquivo cobrem as costuras que nenhum teste de unidade
alcanca: os valores numericos que precisam concordar entre o Modelfile, o
`.env.example` e o codigo; o comportamento do launcher fora da raiz do
repositorio; e a paridade entre os dois carregadores de `.env` que o
ecossistema usa.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Torx_Coder import core
from Torx_Coder.core import AgentCore

CHAT_MODELFILE = ROOT / "Torx_Configs" / "Torx_Configs"
CODER_MODELFILE = ROOT / "Torx_Configs" / "Torx_Coder_Configs"
ENV_EXAMPLE = ROOT / ".env.example"
LAUNCHER = ROOT / "TorxApp"


def _modelfile_parameter(path, name):
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == "PARAMETER" and parts[1] == name:
            return float(parts[2]) if "." in parts[2] else int(parts[2])
    return None


def _env_example_values():
    from dotenv import dotenv_values

    return {
        key: value
        for key, value in dotenv_values(ENV_EXAMPLE).items()
        if value is not None
    }


# ---------------------------------------------------------------------------
# Modelfile / .env.example / codigo: os numeros precisam concordar
# ---------------------------------------------------------------------------

def test_agent_num_ctx_matches_the_coder_modelfile():
    values = _env_example_values()

    assert _modelfile_parameter(CODER_MODELFILE, "num_ctx") == int(
        values["AGENT_NUM_CTX"]
    )
    assert int(values["AGENT_NUM_CTX"]) == AgentCore.NUM_CTX


def test_shared_temperature_matches_both_modelfiles():
    values = _env_example_values()

    assert float(values["TEMPERATURE"]) == _modelfile_parameter(
        CHAT_MODELFILE, "temperature"
    )
    assert float(values["TEMPERATURE"]) == _modelfile_parameter(
        CODER_MODELFILE, "temperature"
    )


def test_agent_context_budget_fits_the_agent_window():
    values = _env_example_values()
    budget_chars = int(values["AGENT_MAX_CONTEXT_CHARS"])
    window_tokens = int(values["AGENT_NUM_CTX"])
    budget_tokens = budget_chars / AgentCore.CHARS_PER_TOKEN

    assert budget_tokens <= window_tokens


@pytest.mark.xfail(
    strict=False,
    reason=(
        "Lacuna conhecida (MEDIUM): CHAT_MAX_CONTEXT_CHARS=24000 caracteres "
        "equivale a ~8000 tokens pela propria estimativa do projeto "
        "(AgentCore.CHARS_PER_TOKEN=3), mas o Modelfile Torx_Configs declara "
        "num_ctx 2048 e o Torx-Chat nao envia num_ctx. O Torx-Code deriva o "
        "orcamento de num_ctx e envia num_ctx; o Torx-Chat nao faz nenhum dos "
        "dois, entao o Ollama trunca o prompt em silencio. A correcao esta em "
        "curso no PR #27 (CHAT_NUM_CTX=2048, orcamento 4608); strict=False "
        "para que o XPASS nao quebre o CI quando aquele PR entrar. Remova o "
        "marcador junto com a correcao."
    ),
)
def test_chat_context_budget_fits_the_chat_window():
    values = _env_example_values()
    budget_chars = int(values["CHAT_MAX_CONTEXT_CHARS"])
    window_tokens = _modelfile_parameter(CHAT_MODELFILE, "num_ctx")
    budget_tokens = budget_chars / AgentCore.CHARS_PER_TOKEN

    assert budget_tokens <= window_tokens


# ---------------------------------------------------------------------------
# Launcher: portabilidade e propagacao de erro do interpretador
# ---------------------------------------------------------------------------

_RESOLVER = """#!/bin/sh
# Resolve o alvo pedido pelo launcher contra o diretorio de trabalho atual e
# falha com 3 quando o arquivo nao existe. Permite verificar a portabilidade do
# launcher sem iniciar as interfaces Textual.
if [ "$1" = "-m" ]; then
    module=$(printf '%s' "$2" | tr '.' '/')
    [ -f "$module.py" ] && exit 0
    exit 3
fi
[ -f "$1" ] && exit 0
exit 3
"""


@pytest.fixture
def resolver_bin(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    python = bin_dir / "python3"
    python.write_text(_RESOLVER, encoding="utf-8")
    python.chmod(0o755)
    return bin_dir


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Lacuna conhecida (MEDIUM): Run.c chama caminhos relativos "
        "('Torx_Chat/torx_chat.py' e '-m Torx_Coder.torx_coder'), resolvidos "
        "contra o diretorio de trabalho do chamador. Executar o TorxApp por "
        "symlink, atalho de desktop ou de outro diretorio falha com erro cru "
        "do Python. Remova este xfail quando o launcher resolver os alvos a "
        "partir do proprio diretorio."
    ),
)
@pytest.mark.parametrize("choice", ["1", "2"])
def test_launcher_reaches_its_targets_from_any_working_directory(
    tmp_path, resolver_bin, choice
):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    env = dict(os.environ)
    env["PATH"] = f"{resolver_bin}{os.pathsep}{env.get('PATH', '')}"

    result = subprocess.run(
        [str(LAUNCHER), choice],
        cwd=elsewhere,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_launcher_maps_a_missing_module_to_a_failure(tmp_path):
    """Um alvo Python inexistente precisa sair com erro, nunca com 0."""

    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)

    result = subprocess.run(
        [str(LAUNCHER), "2"],
        cwd=elsewhere,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode != 0
    assert "Torx_Coder" in result.stderr + result.stdout


# ---------------------------------------------------------------------------
# Os dois carregadores de .env precisam concordar no arquivo versionado
# ---------------------------------------------------------------------------

def test_both_env_loaders_agree_on_the_shipped_example(tmp_path):
    """O `.env.example` precisa valer o mesmo nas duas aplicacoes."""

    from dotenv import load_dotenv

    path = tmp_path / ".env.example"
    path.write_text(ENV_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")

    saved = dict(os.environ)
    try:
        os.environ.clear()
        load_dotenv(path, override=False)
        from_dotenv = dict(os.environ)

        os.environ.clear()
        core._load_dotenv(path)
        from_core = dict(os.environ)
    finally:
        os.environ.clear()
        os.environ.update(saved)

    assert from_dotenv == from_core
    assert from_dotenv["LLM_MODEL"] == "qwen2.5:3b"
    assert from_dotenv["AGENT_MODEL"] == "qwen2.5-coder:3b"


def test_coder_reads_a_nested_env_only_without_a_root_env(tmp_path):
    """Documentado no README: `Torx_Coder/.env` so vale sem `.env` na raiz."""

    repo = tmp_path / "repo"
    (repo / "Torx_Coder").mkdir(parents=True)
    for name in ("__init__.py", "core.py", "tools.py", "torx_coder.py", "workspace.py"):
        (repo / "Torx_Coder" / name).write_bytes(
            (ROOT / "Torx_Coder" / name).read_bytes()
        )

    probe = (
        "import sys; sys.path.insert(0, '.');"
        "from Torx_Coder.torx_coder import TorxApp;"
        "print(TorxApp().model)"
    )

    def resolved_model():
        result = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=120,
            check=True,
        )
        return result.stdout.strip().splitlines()[-1]

    (repo / "Torx_Coder" / ".env").write_text(
        "AGENT_MODEL=nested:1b\n", encoding="utf-8"
    )
    assert resolved_model() == "nested:1b"

    (repo / ".env").write_text("AGENT_MODEL=root:2b\n", encoding="utf-8")
    assert resolved_model() == "root:2b"
