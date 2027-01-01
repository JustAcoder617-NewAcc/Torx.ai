import hashlib
import os
import stat

import pytest

from Torx_Coder.workspace import Workspace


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


def test_edit_missing_snippet_suggests_the_closest_lines(ws):
    ws.write(
        "app.py",
        "linha 1\n\ndef calcular_total(valor, taxa):\n    return valor + taxa\n",
    )

    with pytest.raises(ValueError) as error:
        ws.edit("app.py", "def calcular_totl(valor, taxa):", "def novo():")

    message = str(error.value)
    assert "Trecho não encontrado" in message
    assert "Trecho mais próximo no arquivo (linha 3)" in message
    assert "def calcular_total(valor, taxa):" in message


def test_edit_missing_snippet_without_similar_content_has_no_hint(ws):
    ws.write("app.py", "x = 1\n")

    with pytest.raises(ValueError) as error:
        ws.edit("app.py", "zzz_nada_parecido", "y = 2")

    message = str(error.value)
    assert "Trecho não encontrado" in message
    assert "Trecho mais próximo" not in message


def test_edit_hint_is_skipped_for_very_large_files(ws, monkeypatch):
    ws.write("app.py", "def calcular_total(valor, taxa):\n    return valor + taxa\n")
    monkeypatch.setattr(ws, "MAX_EDIT_HINT_SCAN", 5)

    with pytest.raises(ValueError) as error:
        ws.edit("app.py", "def calcular_totl(valor, taxa):", "x = 1")

    assert "Trecho mais próximo" not in str(error.value)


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


def test_create_directory_creates_nested_directories(ws):
    assert ws.create_directory("pkg/sub") == "Diretório criado: pkg/sub"
    assert (ws.root / "pkg" / "sub").is_dir()


def test_create_directory_blocks_path_traversal(ws):
    with pytest.raises(PermissionError):
        ws.create_directory("../fora")


def test_rename_file_moves_content(ws):
    ws.write("antigo.py", "x = 1\n")

    assert ws.rename_file("antigo.py", "novo.py") == (
        "Arquivo renomeado: antigo.py -> novo.py"
    )
    assert not (ws.root / "antigo.py").exists()
    assert ws.read("novo.py") == "x = 1\n"


def test_rename_file_requires_missing_source_and_free_destination(ws):
    ws.write("a.py", "x = 1\n")

    with pytest.raises(FileNotFoundError):
        ws.rename_file("nao_existe.py", "b.py")

    with pytest.raises(FileExistsError):
        ws.rename_file("a.py", "a.py")


def test_rename_file_requires_existing_destination_directory(ws):
    ws.write("a.py", "x = 1\n")

    with pytest.raises(FileNotFoundError, match="destino"):
        ws.rename_file("a.py", "pasta/b.py")


def test_copy_file_keeps_source(ws):
    ws.write("origem.py", "x = 1\n")

    assert ws.copy_file("origem.py", "copia.py") == (
        "Arquivo copiado: origem.py -> copia.py"
    )
    assert ws.read("origem.py") == "x = 1\n"
    assert ws.read("copia.py") == "x = 1\n"


def test_copy_file_preserves_source_mode(ws):
    ws.write("script.sh", "#!/bin/sh\necho ok\n")
    (ws.root / "script.sh").chmod(0o755)

    ws.copy_file("script.sh", "copia.sh")

    mode = stat.S_IMODE((ws.root / "copia.sh").stat().st_mode)
    assert mode == 0o755


def test_copy_file_refuses_sensitive_destination(ws):
    ws.write("origem.py", "x = 1\n")

    with pytest.raises(PermissionError):
        ws.copy_file("origem.py", ".env")


def test_copy_file_refuses_sensitive_source(ws):
    (ws.root / ".env").write_text("SECRET=1\n")

    with pytest.raises(PermissionError):
        ws.copy_file(".env", "vazado.txt")


def test_move_file_relocates_content(ws):
    ws.write("a.py", "x = 1\n")
    ws.create_directory("destino")

    assert ws.move_file("a.py", "destino/a.py") == (
        "Arquivo movido: a.py -> destino/a.py"
    )
    assert not (ws.root / "a.py").exists()
    assert ws.read("destino/a.py") == "x = 1\n"


def test_read_lines_numbers_selected_range(ws):
    ws.write("app.py", "um\ndois\ntres\nquatro\n")

    assert ws.read_lines("app.py", 2, 3) == "2: dois\n3: tres"
    assert ws.read_lines("app.py", 1) == (
        "1: um\n2: dois\n3: tres\n4: quatro"
    )


def test_read_lines_rejects_invalid_range(ws):
    ws.write("app.py", "um\ndois\n")

    with pytest.raises(ValueError, match="start"):
        ws.read_lines("app.py", 0)

    with pytest.raises(ValueError, match="start"):
        ws.read_lines("app.py", True)

    with pytest.raises(ValueError, match="end"):
        ws.read_lines("app.py", 2, 1)


def test_read_lines_reports_range_beyond_end_of_file(ws):
    ws.write("app.py", "um\ndois\n")

    result = ws.read_lines("app.py", 10)

    assert result.startswith("Erro:")
    assert "2 linha(s)" in result


def test_tree_directory_shows_structure_and_excludes(ws):
    ws.write("app.py", "")
    ws.write("sub/mod.py", "")
    (ws.root / "__pycache__").mkdir()
    (ws.root / "__pycache__" / "x.pyc").write_text("")
    (ws.root / ".env").write_text("SECRET=1\n")

    tree = ws.tree_directory(".")

    assert "app.py" in tree
    assert "sub/" in tree
    assert "mod.py" in tree
    assert "__pycache__" not in tree
    assert ".env" not in tree


def test_tree_directory_respects_max_depth(ws):
    ws.write("nivel1/nivel2/arquivo.py", "")

    tree = ws.tree_directory(".", max_depth=1)

    assert "nivel1/" in tree
    assert "nivel2" not in tree


def test_tree_directory_rejects_invalid_max_depth(ws):
    for value in (0, 21, "3", True):
        with pytest.raises(ValueError, match="max_depth"):
            ws.tree_directory(".", value)


def test_tree_directory_rejects_file_path(ws):
    ws.write("app.py", "")

    with pytest.raises(NotADirectoryError):
        ws.tree_directory("app.py")


def test_get_file_info_describes_file(ws):
    ws.write("app.py", "x = 1\n")

    info = ws.get_file_info("app.py")

    assert "Arquivo: app.py" in info
    assert "Extensão: .py" in info
    assert "Tamanho: 6 bytes" in info


def test_get_file_info_requires_existing_file(ws):
    with pytest.raises(FileNotFoundError):
        ws.get_file_info("nao_existe.py")


def test_get_file_hash_matches_sha256(ws):
    ws.write("app.py", "x = 1\n")

    assert ws.get_file_hash("app.py") == hashlib.sha256(b"x = 1\n").hexdigest()


def test_get_file_hash_requires_existing_file(ws):
    with pytest.raises(FileNotFoundError):
        ws.get_file_hash("nao_existe.py")


def test_compare_files_reports_identical_files(ws):
    ws.write("a.py", "x = 1\n")
    ws.write("b.py", "x = 1\n")

    assert ws.compare_files("a.py", "b.py") == "Os arquivos são idênticos."


def test_compare_files_returns_unified_diff(ws):
    ws.write("a.py", "x = 1\n")
    ws.write("b.py", "x = 2\n")

    diff = ws.compare_files("a.py", "b.py")

    assert "--- a.py" in diff
    assert "+++ b.py" in diff
    assert "-x = 1" in diff
    assert "+x = 2" in diff


def test_count_lines_counts_total_and_empty_lines(ws):
    ws.write("app.py", "um\n\ndois\n")

    report = ws.count_lines("app.py")

    assert "Total de linhas: 3" in report
    assert "Linhas não vazias: 2" in report
    assert "Linhas vazias: 1" in report


def test_compare_files_reports_a_trailing_newline_difference(ws):
    ws.write("a.py", "x = 1\n")
    ws.write("b.py", "x = 1")

    diff = ws.compare_files("a.py", "b.py")

    assert diff
    assert "-x = 1" in diff
    assert "+x = 1" in diff


def test_compare_files_reports_crlf_against_lf(ws):
    (ws.root / "windows.py").write_bytes(b"x = 1\r\ny = 2\r\n")
    (ws.root / "unix.py").write_bytes(b"x = 1\ny = 2\n")

    diff = ws.compare_files("windows.py", "unix.py")

    assert diff
    assert "\r\n" in diff


def test_list_files_emits_paths_that_can_be_read_back(ws):
    ws.write("sub/b.py", "x = 1\n")

    files = ws.list_files()

    assert "sub/b.py" in files
    assert all("\\" not in name for name in files)
    assert ws.read(files[files.index("sub/b.py")]) == "x = 1\n"


def test_get_file_info_does_not_report_the_metadata_change_time_as_creation(ws):
    ws.write("app.py", "x = 1\n")
    target = ws.root / "app.py"
    os.chmod(target, 0o600)

    info = ws.get_file_info("app.py")
    metadata = target.stat()

    if hasattr(metadata, "st_birthtime"):
        # macOS/Windows fornecem a data real de criação.
        assert "Criado: " in info
        assert "Metadados alterados: " not in info
    else:
        # No POSIX st_ctime é a última mudança de metadados, não a criação.
        assert "Criado: " not in info
        assert "Metadados alterados: " in info

    assert (
        f"Modificado: {ws._format_timestamp(metadata.st_mtime)}" in info
    )


@pytest.mark.parametrize(
    "name",
    ["id_rsa", "id_ed25519", "id_ecdsa", "id_dsa"],
)
def test_every_ssh_private_key_name_is_protected(ws, name):
    """`ssh-keygen` gera quatro nomes de chave privada; todos são sensíveis."""

    (ws.root / name).write_text("-----BEGIN PRIVATE KEY-----", encoding="utf-8")

    with pytest.raises(PermissionError):
        ws.read(name)

    assert name not in ws.list_files()
