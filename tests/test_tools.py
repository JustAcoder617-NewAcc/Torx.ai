import pytest
from tools import Tools


def test_execute_unknown_tool(ws):
    workspace = ws
    workspace.root = ws.root
    tools = Tools(workspace)
    assert tools.execute("nao_existe", {}) == "Ferramenta desconhecida."


def test_run_python_missing_file(ws):
    tools = Tools(ws)
    result = tools.run_python("nao_existe.py")
    assert result == "Somente arquivos Python existentes podem ser executados."


def test_run_python_rejects_non_python(ws):
    ws.write("dados.txt", "conteudo")
    tools = Tools(ws)
    result = tools.run_python("dados.txt")
    assert result == "Somente arquivos Python existentes podem ser executados."


def test_run_python_executes_valid_file(ws):
    ws.write("saudacao.py", "print('olá mundo')\n")
    tools = Tools(ws)
    result = tools.run_python("saudacao.py")
    assert "SAÍDA:" in result
    assert "olá mundo" in result
    assert "EXIT CODE: 0" in result


def test_run_python_captures_errors(ws):
    ws.write("erro.py", "raise ValueError('boom')\n")
    tools = Tools(ws)
    result = tools.run_python("erro.py")
    assert "ERROS:" in result
    assert "ValueError" in result
    assert "EXIT CODE: 1" in result


def test_run_python_rejects_path_traversal(ws):
    tools = Tools(ws)
    with pytest.raises(PermissionError):
        tools.run_python("../fora.py")


def test_run_python_is_confined_to_workspace_root(ws, tmp_path):
    outside = tmp_path.parent / "outside_workspace.py"
    outside.write_text("print('vazou')\n")
    try:
        tools = Tools(ws)
        with pytest.raises(PermissionError):
            tools.run_python(str(outside))
    finally:
        outside.unlink(missing_ok=True)
