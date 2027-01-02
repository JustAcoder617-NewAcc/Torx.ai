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

from conftest import make_config, write_env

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

def test_env_example_configures_the_agent_window():
    """A janela e o limite de geracao do agente vem do .env, sem padrao no codigo."""

    values = _env_example_values()
    config = core.load_config(ENV_EXAMPLE)

    assert config.num_ctx == int(values["OLLAMA_NUM_CTX"])
    assert config.num_predict == int(values["OLLAMA_NUM_PREDICT"])
    # O Modelfile do agente continua declarando a janela de fabrica do modelo.
    assert _modelfile_parameter(CODER_MODELFILE, "num_ctx") > 0


def test_shared_temperature_comes_from_the_env():
    values = _env_example_values()
    config = core.load_config(ENV_EXAMPLE)

    assert config.temperature == float(values["TEMPERATURE"])
    # Os Modelfiles continuam declarando a temperatura de fabrica do modelo.
    assert _modelfile_parameter(CHAT_MODELFILE, "temperature") is not None
    assert _modelfile_parameter(CODER_MODELFILE, "temperature") is not None


def test_agent_context_budget_fits_the_agent_window():
    config = core.load_config(ENV_EXAMPLE)
    budget_chars = int(
        config.num_ctx * AgentCore.CHARS_PER_TOKEN * AgentCore.CONTEXT_BUDGET_RATIO
    )
    budget_tokens = budget_chars / AgentCore.CHARS_PER_TOKEN

    assert budget_tokens <= config.num_ctx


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

def test_both_env_loaders_agree_on_the_shipped_example():
    """O leitor do Torx-Code precisa ver o mesmo `.env.example` do python-dotenv."""

    from dotenv import dotenv_values

    from_core = core._read_env_file(ENV_EXAMPLE)
    from_dotenv = {
        key: value
        for key, value in dotenv_values(ENV_EXAMPLE).items()
        if value is not None
    }

    assert from_core == from_dotenv
    assert from_core["LLM_MODEL"] == "Torx.ai:latest"
    assert from_core["AGENT_MODEL"] == "Torx-Coder:latest"


def test_coder_reads_only_the_root_env_file(tmp_path):
    """Um `Torx_Coder/.env` nao substitui o `.env` da raiz."""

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

    def run_probe():
        return subprocess.run(
            [sys.executable, "-c", probe],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    (repo / "Torx_Coder" / ".env").write_text(
        "AGENT_MODEL=nested:1b\n", encoding="utf-8"
    )
    nested_only = run_probe()

    assert nested_only.returncode != 0
    assert "não encontrado" in nested_only.stderr

    write_env(repo / ".env", AGENT_MODEL="root:2b")
    rooted = run_probe()

    assert rooted.returncode == 0
    assert rooted.stdout.strip().splitlines()[-1] == "root:2b"


# ---------------------------------------------------------------------------
# Ferramentas: declaradas ao modelo, documentadas e classificadas
# ---------------------------------------------------------------------------

def _declared_tool_names():
    from Torx_Coder.tools import Tools
    from Torx_Coder.workspace import Workspace

    agent = AgentCore(tools=Tools(Workspace(ROOT)), config=make_config())
    return [definition["function"]["name"] for definition in agent.tool_definitions]


def test_every_declared_tool_is_documented():
    """Uma ferramenta nova precisa aparecer no README e no SYSTEM do Modelfile."""

    names = _declared_tool_names()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    modelfile = CODER_MODELFILE.read_text(encoding="utf-8")

    assert [name for name in names if name not in readme] == []
    assert [name for name in names if name not in modelfile] == []


def test_tool_failures_are_classified_as_errors(tmp_path):
    """Todo erro de ferramenta precisa casar com o prefixo que o agente reconhece."""

    from Torx_Coder.tools import Tools
    from Torx_Coder.workspace import Workspace

    tools = Tools(Workspace(tmp_path))

    failures = [
        ("read_file", {"path": "nao_existe.py"}),
        ("check_python", {"path": "nao_existe.py"}),
        ("write_file", {"path": "a.py", "content": 1}),
        ("edit_file", {"path": "a.py"}),
        ("search_content", {}),
        ("nao_existe", {}),
        ("list_files", "invalido"),
        ("run_python", {"path": "a.py"}),
    ]

    for tool, args in failures:
        result = tools.execute(tool, args)
        assert AgentCore._is_error_result(result), (tool, result)


def test_tool_successes_are_not_classified_as_errors(tmp_path):
    from Torx_Coder.tools import Tools
    from Torx_Coder.workspace import Workspace

    tools = Tools(Workspace(tmp_path))
    (tmp_path / "ok.py").write_text("x = 1\n", encoding="utf-8")

    results = [
        tools.execute("write_file", {"path": "novo.py", "content": "y = 1\n"}),
        tools.execute("check_python", {"path": "ok.py"}),
        tools.execute("list_files", {}),
        tools.execute("read_lines", {"path": "ok.py", "start": 1}),
        tools.execute("tree_directory", {"path": "."}),
    ]

    assert [result for result in results if AgentCore._is_error_result(result)] == []
# requirements.txt e metadados do pacote: a mesma lista de dependencias
# ---------------------------------------------------------------------------

def _requirement_names(lines):
    names = set()

    for line in lines:
        text = line.split("#", 1)[0].strip()

        if not text:
            continue

        for separator in ("==", ">=", "<=", "~=", "!=", ">", "<", "["):
            text = text.split(separator, 1)[0]

        names.add(text.strip().lower().replace("_", "-"))

    return names


def test_packaged_install_declares_every_runtime_requirement():
    """Quem instala pelo pacote nao le o requirements.txt.

    Uma dependencia declarada apenas no requirements.txt falta em tempo de
    execucao: foi assim que `ddgs`, usada pela ferramenta web_search, ficou
    fora do pacote.
    """

    import tomllib

    metadata = tomllib.loads(
        (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    )

    declared = _requirement_names(metadata["project"]["dependencies"])
    required = _requirement_names(
        (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    )

    assert required <= declared, sorted(required - declared)

