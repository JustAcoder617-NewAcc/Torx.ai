
from pathlib import Path
from typing import ClassVar


class Workspace:

    EXCLUDED: ClassVar[set[str]] = {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules"
    }

    def __init__(self):
        self.root = Path.cwd().resolve()

        print(f"[WORKSPACE] {self.root}")

    def resolve(self, path):

        target = (self.root / path).resolve()

        if not target.is_relative_to(self.root):
            raise PermissionError(
                "Caminho fora do workspace!"
            )

        return target

    def read(self, path):

        target = self.resolve(path)

        if not target.is_file():
            return "Arquivo não encontrado."

        return target.read_text(
            encoding="utf-8"
        )

    def write(self, path, content):

        target = self.resolve(path)

        target.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        target.write_text(
            content,
            encoding="utf-8"
        )

        return f"Arquivo salvo: {path}"

    def list_files(self):

        files = []

        for item in self.root.rglob("*"):

            relative = item.relative_to(self.root)

            if any(
                part in self.EXCLUDED
                for part in relative.parts
            ):
                continue

            if item.is_file():
                files.append(str(relative))

        return files

    def delete(self, path):

        target = self.resolve(path)

        if not target.is_file():
            return "Arquivo não encontrado."

        target.unlink()

        return f"Arquivo removido: {path}"
