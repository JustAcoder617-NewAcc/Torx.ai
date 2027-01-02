import sys
import types
from typing import ClassVar
import socket
import sys

import pytest
from conftest import make_config

from Torx_Coder.core import AgentCore
from Torx_Coder.tools import Tools


def test_execute_unknown_tool(ws):
    tools = Tools(ws)
    assert tools.execute("nao_existe", {}) == "Error: Unknown tool: nao_existe"


def test_run_python_is_disabled(ws):
    tools = Tools(ws)
    result = tools.execute("run_python", {"path": "qualquer.py"})
    assert "disabled" in result


def test_execute_rejects_invalid_args(ws):
    tools = Tools(ws)
    assert tools.execute("list_files", "invalido") == "Error: Invalid arguments."


def test_edit_file_replaces_unique_snippet(ws):
    ws.write("app.py", "valor = 1\nprint(valor)\n")
    tools = Tools(ws)

    result = tools.execute(
        "edit_file",
        {
            "path": "app.py",
            "old_string": "valor = 1",
            "new_string": "valor = 2",
        },
    )

    assert result == "Arquivo editado: app.py (1 substituição(ões))"
    assert ws.read("app.py") == "valor = 2\nprint(valor)\n"


def test_edit_file_requires_unique_snippet(ws):
    ws.write("app.py", "x = 1\nx = 1\n")
    tools = Tools(ws)

    result = tools.execute(
        "edit_file",
        {
            "path": "app.py",
            "old_string": "x = 1",
            "new_string": "x = 2",
        },
    )

    assert result.startswith("Error: Tool edit_file:")
    assert "2 vezes" in result
    assert ws.read("app.py") == "x = 1\nx = 1\n"


def test_edit_file_replace_all(ws):
    ws.write("app.py", "x = 1\nx = 1\n")
    tools = Tools(ws)

    result = tools.execute(
        "edit_file",
        {
            "path": "app.py",
            "old_string": "x = 1",
            "new_string": "x = 2",
            "replace_all": True,
        },
    )

    assert "2 substituição(ões)" in result
    assert ws.read("app.py") == "x = 2\nx = 2\n"


def test_edit_file_missing_snippet(ws):
    ws.write("app.py", "x = 1\n")
    tools = Tools(ws)

    result = tools.execute(
        "edit_file",
        {
            "path": "app.py",
            "old_string": "inexistente",
            "new_string": "y = 2",
        },
    )

    assert "Trecho não encontrado" in result


def test_edit_file_validates_arguments(ws):
    ws.write("app.py", "x = 1\n")
    tools = Tools(ws)

    result = tools.execute(
        "edit_file",
        {"path": "app.py", "old_string": "", "new_string": "x = 2"},
    )
    assert "old_string" in result

    result = tools.execute(
        "edit_file",
        {"path": "app.py", "old_string": "x = 1", "new_string": 2},
    )
    assert "new_string" in result

    result = tools.execute(
        "edit_file",
        {
            "path": "app.py",
            "old_string": "x = 1",
            "new_string": "x = 2",
            "replace_all": "sim",
        },
    )
    assert "replace_all" in result


def test_write_file_requires_text_content(ws):
    tools = Tools(ws)
    result = tools.execute("write_file", {"path": "a.py", "content": 123})
    assert "must be a string" in result


def test_check_python_accepts_valid_file(ws):
    ws.write("ok.py", "def soma(a, b):\n    return a + b\n")
    tools = Tools(ws)

    assert tools.execute("check_python", {"path": "ok.py"}) == "Valid syntax: ok.py"


def test_check_python_reports_syntax_error(ws):
    ws.write("quebrado.py", "def soma(a, b):\n    return a +\n")
    tools = Tools(ws)

    result = tools.execute("check_python", {"path": "quebrado.py"})
    assert result.startswith("Error: Invalid syntax:")
    assert "Line:" in result


def test_check_python_missing_file(ws):
    tools = Tools(ws)
    assert tools.execute("check_python", {"path": "nao_existe.py"}) == (
        "Error: File not found."
    )


def test_check_python_rejects_non_python(ws):
    ws.write("dados.txt", "conteudo")
    tools = Tools(ws)

    result = tools.execute("check_python", {"path": "dados.txt"})
    assert "Only Python files (.py)" in result


def test_search_content_normalizes_extensions(ws):
    ws.write("app.py", "needle = 1\n")
    ws.write("notas.txt", "needle em texto\n")
    tools = Tools(ws)

    result = tools.execute(
        "search_content",
        {"query": "needle", "extensions": ["py"]},
    )

    assert "app.py:1" in result
    assert "notas.txt" not in result


def test_search_content_rejects_invalid_extensions(ws):
    tools = Tools(ws)
    result = tools.execute(
        "search_content",
        {"query": "needle", "extensions": "py"},
    )
    assert "extensions must be a list" in result


def test_check_python_reports_syntax_when_content_starts_with_error_prefix(ws):
    ws.write("quebrado.py", "Erro: isso não é Python válido\n")
    tools = Tools(ws)

    result = tools.execute("check_python", {"path": "quebrado.py"})

    assert result.startswith("Error: Invalid syntax:")


def test_search_content_finds_file_starting_with_error_prefix(ws):
    ws.write("notas.txt", "Erro: agulha especial\n")
    tools = Tools(ws)

    result = tools.execute("search_content", {"query": "agulha"})

    assert "notas.txt:1" in result


def test_search_content_rejects_blank_query(ws):
    tools = Tools(ws)

    result = tools.execute("search_content", {"query": "   "})

    assert "required" in result


def test_search_content_normalizes_extension_case_and_spaces(ws):
    ws.write("app.py", "needle = 1\n")
    tools = Tools(ws)

    result = tools.execute(
        "search_content",
        {"query": "needle", "extensions": [" PY "]},
    )

    assert "app.py:1" in result


def test_every_tool_declared_to_the_model_is_implemented(ws):
    agent = AgentCore(
        tools=Tools(ws),
        config=make_config(),
    )

    missing = [
        definition["function"]["name"]
        for definition in agent.tool_definitions
        if not callable(getattr(Tools, definition["function"]["name"], None))
    ]

    assert missing == []


def test_every_declared_tool_executes_without_attribute_error(ws, fake_ddgs):
def test_every_declared_tool_executes_without_attribute_error(ws, monkeypatch):
    ws.write("app.py", "x = 1\n")
    ws.write("outro.py", "x = 2\n")
    ws.create_directory("pasta")
    tools = Tools(ws)

    # web_search sai daqui pela falha de conexão: o teste não pode depender
    # da internet nem gastar o tempo limite da verificação de rede.
    def offline(*args, **kwargs):
        raise OSError("sem rede")

    monkeypatch.setattr(socket, "create_connection", offline)

    agent = AgentCore(
        tools=tools,
        config=make_config(),
    )

    fake_ddgs.results = [{"title": "A", "href": "u", "body": "b"}]

    arguments = {
        "list_files": {},
        "read_file": {"path": "app.py"},
        "write_file": {"path": "novo.py", "content": "y = 1\n"},
        "edit_file": {
            "path": "novo.py",
            "old_string": "y = 1",
            "new_string": "y = 2",
        },
        "delete_file": {"path": "novo.py"},
        "search_files": {"query": "app"},
        "search_content": {"query": "x = 1"},
        "web_search": {"query": "python", "max_results": 1},
        "web_search": {"query": "torx"},
        "list_directory": {"path": "pasta"},
        "inspect_file": {"path": "app.py"},
        "check_python": {"path": "app.py"},
        "create_directory": {"path": "criada"},
        "rename_file": {"path": "app.py", "new_path": "renomeado.py"},
        "copy_file": {"path": "renomeado.py", "destination": "copia.py"},
        "move_file": {"path": "copia.py", "destination": "pasta/copia.py"},
        "read_lines": {"path": "renomeado.py", "start": 1, "end": 1},
        "tree_directory": {"path": ".", "max_depth": 2},
        "get_file_info": {"path": "renomeado.py"},
        "get_file_hash": {"path": "renomeado.py"},
        "compare_files": {"path1": "renomeado.py", "path2": "outro.py"},
        "count_lines": {"path": "renomeado.py"},
    }

    declared = {
        definition["function"]["name"]
        for definition in agent.tool_definitions
    }

    assert declared == set(arguments)

    for name in sorted(declared):
        result = tools.execute(name, arguments[name])
        assert "has no attribute" not in str(result)
        assert not str(result).startswith("Error: Unknown tool")


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("get_file_hash", {"path": "nao_existe.py"}),
        ("get_file_info", {"path": "nao_existe.py"}),
        ("rename_file", {"path": "nao_existe.py", "new_path": "b.py"}),
        ("copy_file", {"path": "nao_existe.py", "destination": "b.py"}),
        ("move_file", {"path": "nao_existe.py", "destination": "b.py"}),
    ],
)
def test_new_tools_report_missing_files_as_errors(ws, tool, args):
    result = Tools(ws).execute(tool, args)

    assert result.startswith(f"Error: Tool {tool}:")
    assert "nao_existe.py" in result


def test_rename_file_requires_new_path(ws):
    ws.write("app.py", "x = 1\n")

    result = Tools(ws).execute("rename_file", {"path": "app.py"})

    assert "new_path" in result


def test_copy_and_move_require_destination(ws):
    ws.write("app.py", "x = 1\n")
    tools = Tools(ws)

    assert "destination" in tools.execute("copy_file", {"path": "app.py"})
    assert "destination" in tools.execute("move_file", {"path": "app.py"})


def test_compare_files_requires_both_paths(ws):
    result = Tools(ws).execute("compare_files", {"path1": "a.py"})

    assert "path2" in result


def test_tree_directory_rejects_invalid_max_depth(ws):
    result = Tools(ws).execute("tree_directory", {"path": ".", "max_depth": 99})

    assert "max_depth" in result


def test_list_directory_excludes_protected_directories_case_insensitively(ws):
    (ws.root / ".GIT").mkdir()
    (ws.root / ".GIT" / "config").write_text("")
    (ws.root / "venv").mkdir()
    (ws.root / "venv" / "x.py").write_text("")
    ws.write("app.py", "")
    tools = Tools(ws)

    listing = tools.execute("list_directory", {})

    assert "app.py" in listing
    assert ".GIT" not in listing
    assert "venv" not in listing


def test_list_directory_accepts_dot_slash_as_workspace_root(ws):
    ws.write("app.py", "")

    listing = Tools(ws).execute("list_directory", {"path": "./"})

    assert "[FILE] app.py" in listing


def test_tree_directory_accepts_dot_slash_as_workspace_root(ws):
    ws.write("app.py", "")

    tree = Tools(ws).execute("tree_directory", {"path": "./"})

    assert "app.py" in tree
    assert not tree.startswith("Error:")


def test_check_python_accepts_a_utf8_bom(ws):
    bom_file = ws.root / "com_bom.py"
    bom_file.write_bytes("\ufeffdef soma(a, b):\n    return a + b\n".encode())

    assert Tools(ws).execute("check_python", {"path": "com_bom.py"}) == (
        "Valid syntax: com_bom.py"
    )


def test_check_python_still_reports_errors_in_a_bom_file(ws):
    (ws.root / "bom_quebrado.py").write_bytes(
        "\ufeffdef soma(a, b):\n    return a +\n".encode()
    )

    result = Tools(ws).execute("check_python", {"path": "bom_quebrado.py"})

    assert result.startswith("Error: Invalid syntax:")


# ============================================================
# PESQUISA NA INTERNET
# ============================================================


class FakeDDGSError(Exception):
    pass


class FakeRateLimitError(FakeDDGSError):
    pass


class FakeTimeoutError(FakeDDGSError):
    pass


class FakeDDGS:
    """Cliente de busca falso: nenhum teste toca a rede."""

    results: ClassVar[list] = []
    error: ClassVar[Exception | None] = None
    calls: ClassVar[list] = []

    def __init__(self, timeout=None):
        self.timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def text(self, query, max_results=5):
        FakeDDGS.calls.append((query, max_results, self.timeout))

        if FakeDDGS.error is not None:
            raise FakeDDGS.error

        return list(FakeDDGS.results)


@pytest.fixture
def fake_ddgs(monkeypatch):
    module = types.ModuleType("ddgs")
    module.DDGS = FakeDDGS
    exceptions = types.ModuleType("ddgs.exceptions")
    exceptions.DDGSException = FakeDDGSError
    exceptions.RatelimitException = FakeRateLimitError
    exceptions.TimeoutException = FakeTimeoutError
    module.exceptions = exceptions

    FakeDDGS.results = []
    FakeDDGS.error = None
    FakeDDGS.calls = []

    monkeypatch.setitem(sys.modules, "ddgs", module)
    monkeypatch.setitem(sys.modules, "ddgs.exceptions", exceptions)
    return FakeDDGS


def test_web_search_formats_results(ws, fake_ddgs):
    fake_ddgs.results = [
        {"title": "Docs", "href": "https://example.com/a", "body": "Resumo A"},
        {"title": "Guia", "href": "https://example.com/b", "body": "Resumo B"},
    ]

    result = Tools(ws).execute("web_search", {"query": "python", "max_results": 2})

    assert "Result 1" in result
    assert "Title: Docs" in result
    assert "URL: https://example.com/a" in result
    assert "Description: Resumo A" in result
    assert "Result 2" in result
    assert fake_ddgs.calls == [("python", 2, Tools.WEB_SEARCH_TIMEOUT)]


def test_web_search_defaults_to_five_results(ws, fake_ddgs):
    fake_ddgs.results = [{"title": "A", "href": "u", "body": "b"}]

    Tools(ws).execute("web_search", {"query": "  python  "})

    assert fake_ddgs.calls == [("python", 5, Tools.WEB_SEARCH_TIMEOUT)]


def test_web_search_reports_when_there_are_no_results(ws, fake_ddgs):
    result = Tools(ws).execute("web_search", {"query": "python"})

    assert result == "No search results found."


def test_web_search_falls_back_when_fields_are_missing(ws, fake_ddgs):
    fake_ddgs.results = [{}]

    result = Tools(ws).execute("web_search", {"query": "python"})

    assert "Title: Untitled" in result
    assert "URL: URL unavailable" in result
    assert "Description: No description available" in result


def test_web_search_clips_long_descriptions(ws, fake_ddgs):
    fake_ddgs.results = [
        {"title": "A", "href": "u", "body": "palavra " * 500},
    ]

    result = Tools(ws).execute("web_search", {"query": "python"})
    description = result.split("Description: ", 1)[1]

    assert description.endswith("...")
    assert len(description) <= Tools.WEB_SEARCH_MAX_DESCRIPTION_CHARS + 3


@pytest.mark.parametrize("args", [{}, {"query": ""}, {"query": "   "}, {"query": 7}])
def test_web_search_requires_a_query(ws, fake_ddgs, args):
    result = Tools(ws).execute("web_search", args)

    assert result == "Error: The search query is required."
    assert fake_ddgs.calls == []


@pytest.mark.parametrize("value", ["3", 0, 11, True, 2.5, None])
def test_web_search_validates_max_results(ws, fake_ddgs, value):
    result = Tools(ws).execute(
        "web_search",
        {"query": "python", "max_results": value},
    )

    assert result.startswith("Error: max_results must be")
    assert fake_ddgs.calls == []


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (FakeRateLimitError("limite"), "rate limit"),
        (FakeTimeoutError("timeout"), "timed out"),
        (FakeDDGSError("servico"), "currently unavailable"),
        (OSError("sem rede"), "Unable to connect"),
        (RuntimeError("inesperado"), "unexpected error"),
    ],
)
def test_web_search_reports_the_failure_kind(ws, fake_ddgs, error, expected):
    fake_ddgs.error = error

    result = Tools(ws).execute("web_search", {"query": "python"})

    assert result.startswith("Error:")
    assert expected in result


def test_web_search_reports_a_missing_package(ws, monkeypatch):
    monkeypatch.setitem(sys.modules, "ddgs", None)

    result = Tools(ws).execute("web_search", {"query": "python"})

    assert result.startswith("Error: Web search is unavailable")
    assert "ddgs" in result


def test_web_search_is_declared_and_dispatched(ws, fake_ddgs):
    agent = AgentCore(tools=Tools(ws), config=make_config())
    declared = {
        definition["function"]["name"]
        for definition in agent.tool_definitions
    }

    assert "web_search" in declared

    fake_ddgs.results = [{"title": "A", "href": "u", "body": "b"}]
    result = Tools(ws).execute("web_search", {"query": "python"})

    assert result.startswith("Result 1")
    assert result.startswith("Erro: sintaxe inválida:")


def test_tool_errors_keep_the_prefix_the_agent_recognises(ws):
    """O agente só marca `tool_error` quando o resultado começa com "Erro:".

    `AgentCore._is_error_result` compara com o prefixo em português; uma
    mensagem de falha em outro idioma seria exibida na interface como sucesso.
    """

    tools = Tools(ws)

    assert AgentCore._is_error_result(
        tools.execute("read_file", {"path": "nao_existe.py"})
    )
    assert AgentCore._is_error_result(
        tools.execute("check_python", {"path": "nao_existe.py"})
    )
    assert AgentCore._is_error_result(tools.execute("nao_existe", {}))

    ws.write("ok.py", "x = 1\n")
    assert not AgentCore._is_error_result(
        tools.execute("check_python", {"path": "ok.py"})
    )


class _FakeConnection:
    def close(self):
        pass


def _patch_web_search(monkeypatch, results):
    """Substitui o cliente de busca para o teste não sair da máquina."""

    import ddgs

    class _FakeDDGS:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_exception):
            return False

        def text(self, query, max_results=5):
            return results

    monkeypatch.setattr(ddgs, "DDGS", _FakeDDGS)
    monkeypatch.setattr(
        socket, "create_connection", lambda *_args, **_kwargs: _FakeConnection()
    )


def test_web_search_validates_arguments(ws, monkeypatch):
    tools = Tools(ws)
    _patch_web_search(monkeypatch, [])

    assert tools.execute("web_search", {"query": "   "}) == (
        "Erro: o termo de busca é obrigatório."
    )
    assert tools.execute(
        "web_search", {"query": "torx", "max_results": "5"}
    ) == "Erro: max_results precisa ser um inteiro."
    assert tools.execute(
        "web_search", {"query": "torx", "max_results": 99}
    ) == "Erro: max_results precisa estar entre 1 e 10."


def test_web_search_reports_a_missing_connection(ws, monkeypatch):
    def offline(*args, **kwargs):
        raise OSError("sem rede")

    monkeypatch.setattr(socket, "create_connection", offline)

    result = Tools(ws).execute("web_search", {"query": "torx"})

    assert result.startswith("Erro: nenhuma conexão")


def test_web_search_reports_a_missing_ddgs_package(ws, monkeypatch):
    monkeypatch.setitem(sys.modules, "ddgs", None)

    result = Tools(ws).execute("web_search", {"query": "torx"})

    assert "ddgs" in result
    assert result.startswith("Erro:")


def test_web_search_formats_the_results(ws, monkeypatch):
    _patch_web_search(
        monkeypatch,
        [
            {
                "title": "Torx",
                "href": "https://example.com/torx",
                "body": "Chatbot local",
            }
        ],
    )

    result = Tools(ws).execute("web_search", {"query": "torx"})

    assert "Resultado 1" in result
    assert "Título: Torx" in result
    assert "URL: https://example.com/torx" in result
    assert "Descrição: Chatbot local" in result


def test_web_search_reports_when_nothing_is_found(ws, monkeypatch):
    _patch_web_search(monkeypatch, [])

    result = Tools(ws).execute("web_search", {"query": "torx"})

    assert result == "Nenhum resultado de busca encontrado."


def test_web_search_skips_malformed_results(ws, monkeypatch):
    _patch_web_search(
        monkeypatch,
        [
            "resultado fora do formato",
            {"title": "Torx", "href": "https://example.com", "body": "ok"},
        ],
    )

    result = Tools(ws).execute("web_search", {"query": "torx"})

    assert "falha inesperada" not in result
    assert "Resultado 1" in result
    assert "Título: Torx" in result
