import pytest
from workspace import Workspace


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    workspace = Workspace()
    workspace.root = tmp_path.resolve()
    return workspace


def test_resolve_rejects_path_traversal(ws):
    with pytest.raises(PermissionError):
        ws.resolve("../outside")


def test_resolve_stays_inside_workspace(ws):
    target = ws.resolve("sub/dir/file.py")
    assert target == ws.root / "sub" / "dir" / "file.py"
    assert target.is_relative_to(ws.root)


def test_read_missing_file(ws):
    assert ws.read("nao_existe.py") == "Arquivo não encontrado."


def test_write_and_read_roundtrip(ws):
    assert ws.write("exemplo.py", "x = 1\n") == "Arquivo salvo: exemplo.py"
    assert ws.read("exemplo.py") == "x = 1\n"


def test_list_files(ws):
    ws.write("a.py", "")
    ws.write("sub/b.py", "")
    (ws.root / "sub").mkdir(exist_ok=True)
    files = ws.list_files()
    assert "a.py" in files
    assert "sub/b.py" in files


def test_list_files_excludes_venv_and_pycache(ws):
    (ws.root / "venv").mkdir()
    (ws.root / "venv" / "x.py").write_text("")
    (ws.root / "__pycache__").mkdir()
    (ws.root / "__pycache__" / "x.cpython-313.pyc").write_text("")
    ws.write("real.py", "")
    files = ws.list_files()
    assert "real.py" in files
    assert not any(part.startswith("venv") for f in files for part in f.split("/"))
    assert not any("__pycache__" in f for f in files)


def test_delete_file(ws):
    ws.write("para_apagar.py", "")
    assert ws.delete("para_apagar.py") == "Arquivo removido: para_apagar.py"
    assert not (ws.root / "para_apagar.py").exists()


def test_delete_missing_file(ws):
    assert ws.delete("nao_existe.py") == "Arquivo não encontrado."
