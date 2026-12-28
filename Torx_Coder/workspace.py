import os
import secrets
import stat
from pathlib import Path, PureWindowsPath
from typing import ClassVar
import hashlib
import difflib

class Workspace:

    EXCLUDED: ClassVar[set[str]] = {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules",
        ".idea",
        ".vscode",
    }

    SENSITIVE_FILES: ClassVar[set[str]] = {
        ".env",
        ".env.local",
        ".env.production",
        "id_rsa",
        "id_ed25519",
        "credentials.json",
    }

    MAX_READ_SIZE = 5 * 1024 * 1024
    MAX_WRITE_SIZE = 5 * 1024 * 1024
    MAX_LIST_FILES = 5000

    def __init__(self, root=None):
        if root is None:
            self.root = Path.cwd().resolve()
        else:
            self.root = Path(root).resolve()

        if not self.root.is_dir():
            raise RuntimeError("Workspace inválido.")

    def is_sensitive(self, path):
        name = path.name.lower()

        if name in self.SENSITIVE_FILES:
            return True

        if name.startswith(".env.") and name != ".env.example":
            return True

        return path.suffix.lower() in {".pem", ".key", ".p12", ".pfx"}

    def _is_sensitive(self, path):
        return self.is_sensitive(path)

    def resolve(self, path):

        if not isinstance(path, str) or not path.strip():
            raise ValueError("Caminho inválido.")

        if "\x00" in path or "\\" in path:
            raise PermissionError("Caminho não permitido.")

        relative = Path(path)

        if relative.is_absolute() or PureWindowsPath(path).is_absolute():
            raise PermissionError("Caminho absoluto não permitido.")

        if ".." in relative.parts:
            raise PermissionError("Path traversal bloqueado.")

        if not relative.parts:
            raise PermissionError("Caminho vazio.")

        excluded_lower = {item.lower() for item in self.EXCLUDED}

        if any(part.lower() in excluded_lower for part in relative.parts):
            raise PermissionError("Acesso a diretório protegido.")

        target = self.root / relative

        # Verifica cada componente para rejeitar links simbólicos.
        current = self.root

        for part in relative.parts:
            current = current / part

            if current.is_symlink():
                raise PermissionError(
                    "Links simbólicos não são permitidos."
                )

        target = target.resolve(strict=False)

        if not target.is_relative_to(self.root):
            raise PermissionError("Caminho fora do workspace.")

        if self.is_sensitive(target):
            raise PermissionError("Arquivo sensível protegido.")

        return target

    def read_text(self, path):
        target = self.resolve(path)

        if not target.is_file():
            raise FileNotFoundError(path)

        if target.stat().st_size > self.MAX_READ_SIZE:
            raise ValueError("Arquivo excede o limite de leitura.")

        content = target.read_bytes()

        if b"\x00" in content:
            raise ValueError("Arquivo binário não permitido.")

        try:
            return content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("Arquivo não é UTF-8 válido.") from error

    def read(self, path):

        try:
            return self.read_text(path)
        except FileNotFoundError:
            return "Erro: arquivo não encontrado."

    def write(self, path, content):

        if not isinstance(content, str):
            raise TypeError("O conteúdo precisa ser texto.")

        if len(content.encode("utf-8")) > self.MAX_WRITE_SIZE:
            raise ValueError("Conteúdo excede o limite de escrita.")

        target = self.resolve(path)

        target.parent.mkdir(parents=True, exist_ok=True)

        target = self.resolve(path)

        if target.exists() and not target.is_file():
            raise PermissionError("O destino não é um arquivo.")

        existing_mode = None

        if target.exists():
            existing_mode = stat.S_IMODE(target.stat().st_mode) & 0o777

        temp_path = target.parent / (
            f".{target.name}.{secrets.token_hex(8)}.tmp"
        )

        try:
            handle = os.open(
                temp_path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o666
            )

            with os.fdopen(handle, "w", encoding="utf-8") as temp_file:
                temp_file.write(content)

            if existing_mode is not None:
                os.chmod(temp_path, existing_mode)

            os.replace(temp_path, target)
        except OSError:
            temp_path.unlink(missing_ok=True)
            raise

        return f"Arquivo salvo: {path}"

    def edit(self, path, old_string, new_string, replace_all=False):

        if not isinstance(old_string, str) or not old_string:
            raise ValueError(
                "O trecho antigo precisa ser um texto não vazio."
            )

        if not isinstance(new_string, str):
            raise TypeError("O novo trecho precisa ser texto.")

        if not isinstance(replace_all, bool):
            raise TypeError("replace_all precisa ser booleano.")

        if old_string == new_string:
            raise ValueError(
                "O trecho antigo e o novo são iguais; nada a alterar."
            )

        try:
            content = self.read_text(path)
        except FileNotFoundError:
            return "Erro: arquivo não encontrado."

        occurrences = content.count(old_string)

        if occurrences == 0:
            raise ValueError("Trecho não encontrado no arquivo.")

        if occurrences > 1 and not replace_all:
            raise ValueError(
                f"O trecho aparece {occurrences} vezes no arquivo; "
                "forneça mais contexto ou use replace_all=true."
            )

        if replace_all:
            updated = content.replace(old_string, new_string)
            replacements = occurrences
        else:
            updated = content.replace(old_string, new_string, 1)
            replacements = 1

        self.write(path, updated)

        return (
            f"Arquivo editado: {path} "
            f"({replacements} substituição(ões))"
        )

    def list_files(self):

        files = []
        excluded_lower = {item.lower() for item in self.EXCLUDED}

        for current, directories, filenames in os.walk(
            self.root,
            followlinks=False
        ):

            current_path = Path(current)

            directories[:] = [
                directory
                for directory in directories
                if directory.lower() not in excluded_lower
                and not (current_path / directory).is_symlink()
                and not self.is_sensitive(current_path / directory)
            ]

            for filename in filenames:

                target = current_path / filename

                if target.is_symlink():
                    continue

                if self.is_sensitive(target):
                    continue

                relative = target.relative_to(self.root)

                files.append(str(relative))

                if len(files) >= self.MAX_LIST_FILES:
                    return sorted(files)

        return sorted(files)

    def delete(self, path):

        target = self.resolve(path)

        if not target.is_file():
            return "Erro: arquivo não encontrado."

        target.unlink()

        return f"Arquivo removido: {path}"
