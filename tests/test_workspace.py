import os
import stat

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
    assert ws.read("nao_existe.py") == "Erro: arquivo não encontrado."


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
    assert ws.delete("nao_existe.py") == "Erro: arquivo não encontrado."


def test_edit_replaces_unique_snippet(ws):
    ws.write("app.py", "valor = 1\nprint(valor)\n")
    result = ws.edit("app.py", "valor = 1", "valor = 2")
    assert result == "Arquivo editado: app.py (1 substituição(ões))"
    assert ws.read("app.py") == "valor = 2\nprint(valor)\n"


def test_edit_requires_unique_match_without_replace_all(ws):
    ws.write("app.py", "x = 1\nx = 1\n")
    with pytest.raises(ValueError, match="2 vezes"):
        ws.edit("app.py", "x = 1", "x = 2")
    assert ws.read("app.py") == "x = 1\nx = 1\n"


def test_edit_replace_all(ws):
    ws.write("app.py", "x = 1\nx = 1\n")
    result = ws.edit("app.py", "x = 1", "x = 2", replace_all=True)
    assert "2 substituição(ões)" in result
    assert ws.read("app.py") == "x = 2\nx = 2\n"


def test_edit_missing_snippet(ws):
    ws.write("app.py", "x = 1\n")
    with pytest.raises(ValueError, match="Trecho não encontrado"):
        ws.edit("app.py", "inexistente", "y = 2")


def test_edit_missing_file(ws):
    assert ws.edit("nao_existe.py", "a", "b") == "Erro: arquivo não encontrado."


def test_edit_rejects_invalid_arguments(ws):
    ws.write("app.py", "x = 1\n")

    with pytest.raises(ValueError):
        ws.edit("app.py", "", "x = 2")

    with pytest.raises(TypeError):
        ws.edit("app.py", "x = 1", 2)

    with pytest.raises(ValueError, match="iguais"):
        ws.edit("app.py", "x = 1", "x = 1")


def test_write_does_not_leave_temp_files(ws):
    ws.write("app.py", "x = 1\n")
    ws.write("app.py", "x = 2\n")
    assert sorted(p.name for p in ws.root.iterdir()) == ["app.py"]
    assert ws.read("app.py") == "x = 2\n"


def test_write_new_file_respects_umask(ws):
    previous = os.umask(0o022)
    try:
        ws.write("novo.py", "x = 1\n")
    finally:
        os.umask(previous)

    mode = stat.S_IMODE((ws.root / "novo.py").stat().st_mode)
    assert mode == 0o644


def test_write_preserves_existing_file_mode(ws):
    ws.write("script.py", "x = 1\n")
    target = ws.root / "script.py"
    target.chmod(0o755)

    ws.write("script.py", "x = 2\n")

    assert stat.S_IMODE(target.stat().st_mode) == 0o755
    assert ws.read("script.py") == "x = 2\n"


def test_write_creates_nested_directories(ws):
    ws.write("pkg/sub/app.py", "x = 1\n")
    assert (ws.root / "pkg" / "sub" / "app.py").is_file()


def test_read_text_raises_for_missing_file(ws):
    with pytest.raises(FileNotFoundError):
        ws.read_text("nao_existe.py")


def test_edit_handles_content_starting_with_error_prefix(ws):
    ws.write("notas.txt", "Erro: algo errado\n")

    result = ws.edit("notas.txt", "algo errado", "corrigido")

    assert result == "Arquivo editado: notas.txt (1 substituição(ões))"
    assert ws.read("notas.txt") == "Erro: corrigido\n"


def test_list_files_stays_sorted_when_limit_is_reached(ws, monkeypatch):
    ws.write("z.py", "")
    ws.write("a.py", "")
    ws.write("m.py", "")
    monkeypatch.setattr(ws, "MAX_LIST_FILES", 2)

    files = ws.list_files()

    assert files == sorted(files)
    assert len(files) == 2
