
from pathlib import Path, PureWindowsPath
import os


class Workspace:

    EXCLUDED = {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules",
        ".idea",
        ".vscode",
    }

    SENSITIVE_FILES = {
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

    def __init__(self):
        self.root = Path.cwd().resolve()

        if not self.root.is_dir():
            raise RuntimeError("Workspace inválido.")

        print(f"[WORKSPACE] {self.root}")

    def _is_sensitive(self, path):
        name = path.name.lower()

        if name in self.SENSITIVE_FILES:
            return True

        if name.startswith(".env.") and name != ".env.example":
            return True

        if path.suffix.lower() in {
            ".pem", ".key", ".p12", ".pfx"
        }:
            return True

        return False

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

        if any(part in self.EXCLUDED for part in relative.parts):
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

        if self._is_sensitive(target):
            raise PermissionError("Arquivo sensível protegido.")

        return target

    def read(self, path):

        target = self.resolve(path)

        if not target.is_file():
            return "Arquivo não encontrado."

        if target.stat().st_size > self.MAX_READ_SIZE:
            raise ValueError("Arquivo excede o limite de leitura.")

        content = target.read_bytes()

        if b"\x00" in content:
            raise ValueError("Arquivo binário não permitido.")

        try:
            return content.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("Arquivo não é UTF-8 válido.")

    def write(self, path, content):

        if not isinstance(content, str):
            raise TypeError("O conteúdo precisa ser texto.")

        if len(content.encode("utf-8")) > self.MAX_WRITE_SIZE:
            raise ValueError("Conteúdo excede o limite de escrita.")

        target = self.resolve(path)

        # Cria os diretórios necessários.
        target.parent.mkdir(parents=True, exist_ok=True)

        # Valida novamente depois de criar os diretórios.
        target = self.resolve(path)

        if target.exists() and not target.is_file():
            raise PermissionError("O destino não é um arquivo.")

        target.write_text(
            content,
            encoding="utf-8"
        )

        return f"Arquivo salvo: {path}"

    def list_files(self):

        files = []

        for current, directories, filenames in os.walk(
            self.root,
            followlinks=False
        ):

            current_path = Path(current)

            directories[:] = [
                directory
                for directory in directories
                if directory not in self.EXCLUDED
                and not (current_path / directory).is_symlink()
            ]

            for filename in filenames:

                target = current_path / filename

                if target.is_symlink():
                    continue

                if self._is_sensitive(target):
                    continue

                relative = target.relative_to(self.root)

                files.append(str(relative))

                if len(files) >= self.MAX_LIST_FILES:
                    return files

        return sorted(files)

    def delete(self, path):

        target = self.resolve(path)

        if not target.is_file():
            return "Arquivo não encontrado."

        target.unlink()

        return f"Arquivo removido: {path}"
