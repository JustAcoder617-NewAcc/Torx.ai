import difflib
import hashlib
import os
import secrets
import stat
from datetime import datetime
from pathlib import Path, PureWindowsPath
from typing import ClassVar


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
        "id_ecdsa",
        "id_dsa",
        "credentials.json",
    }

    MAX_READ_SIZE = 5 * 1024 * 1024
    MAX_WRITE_SIZE = 5 * 1024 * 1024
    MAX_LIST_FILES = 5000
    MAX_EDIT_HINT_SCAN = 200_000
    MAX_EDIT_HINT_PATTERN = 4000
    MAX_EDIT_HINT_CHARS = 400
    MIN_EDIT_HINT_MATCH = 8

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

    def _closest_snippet_hint(self, content, old_string):
        """Sugere o trecho do arquivo mais parecido com `old_string`.

        Um `old_string` copiado com espaços ou caracteres ligeiramente errados
        faz o modelo repetir a mesma edição falha. Devolver o trecho real
        próximo dá ao agente o contexto necessário para se corrigir.
        """

        if (
            len(content) > self.MAX_EDIT_HINT_SCAN
            or len(old_string) > self.MAX_EDIT_HINT_PATTERN
            or not old_string.strip()
        ):
            return ""

        matcher = difflib.SequenceMatcher(None, content, old_string, autojunk=False)
        match = matcher.find_longest_match(0, len(content), 0, len(old_string))

        if match.size < self.MIN_EDIT_HINT_MATCH:
            return ""

        start = content.rfind("\n", 0, match.a) + 1
        end = content.find("\n", match.a + match.size)

        if end == -1:
            end = len(content)

        snippet = content[start:end]

        if len(snippet) > self.MAX_EDIT_HINT_CHARS:
            snippet = snippet[: self.MAX_EDIT_HINT_CHARS] + "..."

        line_number = content.count("\n", 0, start) + 1

        return (
            "\nTrecho mais próximo no arquivo (linha "
            f"{line_number}):\n{snippet}"
        )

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
            raise ValueError(
                "Trecho não encontrado no arquivo."
                + self._closest_snippet_hint(content, old_string)
            )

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

                # Separador POSIX: os caminhos listados são reaproveitados
                # como entrada das ferramentas, que recusam "\\" (Windows).
                files.append(relative.as_posix())

                if len(files) >= self.MAX_LIST_FILES:
                    return sorted(files)

        return sorted(files)

    def delete(self, path):

        target = self.resolve(path)

        if not target.is_file():
            return "Erro: arquivo não encontrado."

        target.unlink()

        return f"Arquivo removido: {path}"

    def create_directory(self, path):

        target = self.resolve(path)

        target.mkdir(parents=True, exist_ok=True)

        if not target.is_dir():
            raise PermissionError("O destino não é um diretório.")

        return f"Diretório criado: {path}"

    def _resolve_transfer(self, path, destination):

        source = self.resolve(path)
        target = self.resolve(destination)

        if not source.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {path}")

        if target.exists():
            raise FileExistsError(f"O destino já existe: {destination}")

        if not target.parent.is_dir():
            raise FileNotFoundError(
                "O diretório de destino não existe."
            )

        return source, target

    def rename_file(self, path, new_path):

        source, destination = self._resolve_transfer(path, new_path)

        source.rename(destination)

        return f"Arquivo renomeado: {path} -> {new_path}"

    def copy_file(self, path, destination):

        source, target = self._resolve_transfer(path, destination)

        self.write(destination, self.read_text(path))

        # write() aplica a permissão padrão (0666 & ~umask); a cópia precisa
        # manter a permissão do original, inclusive o bit de execução.
        os.chmod(target, stat.S_IMODE(source.stat().st_mode) & 0o777)

        return f"Arquivo copiado: {path} -> {destination}"

    def move_file(self, path, destination):

        source, target = self._resolve_transfer(path, destination)

        source.rename(target)

        return f"Arquivo movido: {path} -> {destination}"

    def read_lines(self, path, start=1, end=None):

        if (
            not isinstance(start, int)
            or isinstance(start, bool)
            or start < 1
        ):
            raise ValueError("start precisa ser um inteiro positivo.")

        if end is not None and (
            not isinstance(end, int)
            or isinstance(end, bool)
            or end < start
        ):
            raise ValueError("end inválido.")

        lines = self.read_text(path).splitlines()

        if start > len(lines):
            return (
                f"Erro: o arquivo possui {len(lines)} linha(s); "
                f"start={start} está fora do intervalo."
            )

        selected = lines[start - 1:end]

        return "\n".join(
            f"{number}: {line}"
            for number, line in enumerate(selected, start=start)
        )

    def tree_directory(self, path=".", max_depth=5):

        if (
            not isinstance(max_depth, int)
            or isinstance(max_depth, bool)
            or not 1 <= max_depth <= 20
        ):
            raise ValueError("max_depth precisa estar entre 1 e 20.")

        if path in (".", "./"):
            target = self.root
        else:
            target = self.resolve(path)

        if not target.is_dir():
            raise NotADirectoryError(path)

        excluded = {item.lower() for item in self.EXCLUDED}
        results = []
        max_entries = 1000

        def walk(directory, prefix="", depth=0):

            if depth >= max_depth or len(results) >= max_entries:
                return

            try:
                entries = sorted(
                    directory.iterdir(),
                    key=lambda item: (not item.is_dir(), item.name.lower())
                )
            except OSError:
                return

            entries = [
                item for item in entries
                if not item.is_symlink()
                and item.name.lower() not in excluded
                and not self.is_sensitive(item)
            ]

            for index, item in enumerate(entries):

                if len(results) >= max_entries:
                    return

                last = index == len(entries) - 1
                connector = "└── " if last else "├── "

                label = item.name + ("/" if item.is_dir() else "")
                results.append(prefix + connector + label)

                if item.is_dir():
                    walk(
                        item,
                        prefix + ("    " if last else "│   "),
                        depth + 1
                    )

        results.append(target.name + "/")
        walk(target)

        if len(results) >= max_entries:
            results.append("... limite de entradas atingido.")

        return "\n".join(results)

    def get_file_info(self, path):

        target = self.resolve(path)

        if not target.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {path}")

        metadata = target.stat()

        lines = [
            f"Arquivo: {target.name}",
            f"Caminho: {target.relative_to(self.root).as_posix()}",
            f"Extensão: {target.suffix or 'Sem extensão'}",
            f"Tamanho: {metadata.st_size} bytes",
            f"Modificado: {self._format_timestamp(metadata.st_mtime)}",
        ]

        lines.append(self._describe_change_time(metadata))

        return "\n".join(lines)

    @classmethod
    def _describe_change_time(cls, metadata):
        """Descreve a data de criação ou, sem ela, a da última mudança.

        No POSIX `st_ctime` é o instante da última alteração de metadados
        (permissões, dono, link), não a criação do arquivo: reportá-lo como
        "Criado" devolveria uma data errada depois de um `chmod`.
        """

        created = getattr(metadata, "st_birthtime", None)

        if created is not None:
            return f"Criado: {cls._format_timestamp(created)}"

        return (
            "Metadados alterados: "
            f"{cls._format_timestamp(metadata.st_ctime)}"
        )

    @staticmethod
    def _format_timestamp(value):
        return datetime.fromtimestamp(value).strftime("%Y-%m-%d %H:%M:%S")

    def get_file_hash(self, path):

        target = self.resolve(path)

        if not target.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {path}")

        if target.stat().st_size > self.MAX_READ_SIZE:
            raise ValueError("Arquivo excede o limite permitido.")

        digest = hashlib.sha256()

        with target.open("rb") as file:
            for chunk in iter(lambda: file.read(65536), b""):
                digest.update(chunk)

        return digest.hexdigest()

    def compare_files(self, path1, path2):

        content1 = self.read_text(path1)
        content2 = self.read_text(path2)

        if content1 == content2:
            return "Os arquivos são idênticos."

        differences = difflib.unified_diff(
            content1.splitlines(keepends=True),
            content2.splitlines(keepends=True),
            fromfile=path1,
            tofile=path2
        )

        return "".join(differences).rstrip("\n")

    def count_lines(self, path):

        lines = self.read_text(path).splitlines()

        return (
            f"Arquivo: {path}\n"
            f"Total de linhas: {len(lines)}\n"
            f"Linhas não vazias: {sum(1 for line in lines if line.strip())}\n"
            f"Linhas vazias: {sum(1 for line in lines if not line.strip())}"
        )
