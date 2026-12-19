
"""
Sistema de ferramentas do Torx-Coder.

As ferramentas permitem:
- Listar arquivos.
- Ler arquivos.
- Criar e modificar arquivos.
- Excluir arquivos.
- Buscar arquivos por nome.
- Buscar conteúdo dentro dos arquivos.
- Inspecionar diretórios.

Todas as operações de arquivos passam pelo Workspace.
"""

from pathlib import Path


class Tools:

    def __init__(self, workspace):
        self.workspace = workspace

    # ========================================================
    # EXECUTOR PRINCIPAL
    # ========================================================

    def execute(self, tool, args):

        if not isinstance(args, dict):
            return "Erro: argumentos inválidos."

        try:

            if tool == "list_files":
                return self.list_files()

            elif tool == "read_file":
                return self.read_file(args)

            elif tool == "write_file":
                return self.write_file(args)

            elif tool == "delete_file":
                return self.delete_file(args)

            elif tool == "search_files":
                return self.search_files(args)

            elif tool == "search_content":
                return self.search_content(args)

            elif tool == "list_directory":
                return self.list_directory(args)

            elif tool == "inspect_file":
                return self.inspect_file(args)

            elif tool == "run_python":
                return (
                    "Execução Python desativada. "
                    "É necessário implementar um sandbox "
                    "antes de habilitar esta ferramenta."
                )

            return f"Erro: ferramenta desconhecida: {tool}"

        except (ValueError, TypeError, PermissionError, OSError) as error:
            return f"Erro na ferramenta {tool}: {error}"

    # ========================================================
    # VALIDAÇÃO
    # ========================================================

    @staticmethod
    def get_path(args):

        path = args.get("path")

        if not isinstance(path, str) or not path.strip():
            raise ValueError("O argumento path é obrigatório.")

        return path

    # ========================================================
    # LISTAR ARQUIVOS
    # ========================================================

    def list_files(self):

        files = self.workspace.list_files()

        if not files:
            return "Nenhum arquivo encontrado."

        return "\n".join(files)

    # ========================================================
    # LER ARQUIVO
    # ========================================================

    def read_file(self, args):

        path = self.get_path(args)

        return self.workspace.read(path)

    # ========================================================
    # ESCREVER ARQUIVO
    # ========================================================

    def write_file(self, args):

        path = self.get_path(args)
        content = args.get("content")

        if not isinstance(content, str):
            raise ValueError("O conteúdo precisa ser texto.")

        return self.workspace.write(path, content)

    # ========================================================
    # EXCLUIR ARQUIVO
    # ========================================================

    def delete_file(self, args):

        path = self.get_path(args)

        return self.workspace.delete(path)

    # ========================================================
    # BUSCAR ARQUIVOS POR NOME
    # ========================================================

    def search_files(self, args):

        query = args.get("query")

        if not isinstance(query, str) or not query.strip():
            raise ValueError("O argumento query é obrigatório.")

        query = query.lower()

        files = self.workspace.list_files()

        results = [
            file for file in files
            if query in Path(file).name.lower()
        ]

        if not results:
            return "Nenhum arquivo correspondente encontrado."

        return "\n".join(results[:100])

    # ========================================================
    # BUSCAR TEXTO DENTRO DOS ARQUIVOS
    # ========================================================

    def search_content(self, args):

        query = args.get("query")

        if not isinstance(query, str) or not query:
            raise ValueError("O argumento query é obrigatório.")

        extensions = args.get("extensions", [])

        if not isinstance(extensions, list):
            raise ValueError("extensions precisa ser uma lista.")

        if not all(isinstance(ext, str) for ext in extensions):
            raise ValueError("Todas as extensões precisam ser textos.")

        results = []
        files = self.workspace.list_files()

        for relative in files:

            if len(results) >= 100:
                break

            path = Path(relative)

            if extensions and path.suffix.lower() not in extensions:
                continue

            try:
                content = self.workspace.read(relative)

                if not isinstance(content, str):
                    continue

                for line_number, line in enumerate(
                    content.splitlines(),
                    start=1
                ):

                    if query.lower() in line.lower():

                        results.append(
                            f"{relative}:{line_number}: {line.strip()[:300]}"
                        )

                        if len(results) >= 100:
                            break

            except (ValueError, TypeError, PermissionError, OSError):
                continue

        if not results:
            return "Nenhuma ocorrência encontrada."

        return "\n".join(results)

    # ========================================================
    # LISTAR DIRETÓRIO
    # ========================================================

    def list_directory(self, args):

        path = args.get("path", ".")

        if not isinstance(path, str):
            raise ValueError("Caminho inválido.")

        if path == ".":
            target = self.workspace.root
        else:
            target = self.workspace.resolve(path)

        if not target.is_dir():
            return "Diretório não encontrado."

        entries = []

        for item in sorted(target.iterdir(), key=lambda p: p.name.lower()):

            if item.is_symlink():
                continue

            if item.name in self.workspace.EXCLUDED:
                continue

            try:
                relative = item.relative_to(self.workspace.root)

                # Valida também arquivos sensíveis.
                if self.workspace._is_sensitive(item):
                    continue

                if item.is_dir():
                    entries.append(f"[DIR] {relative}")
                elif item.is_file():
                    entries.append(f"[FILE] {relative}")

            except (ValueError, PermissionError):
                continue

            if len(entries) >= 500:
                break

        if not entries:
            return "Diretório vazio."

        return "\n".join(entries)

    # ========================================================
    # INSPECIONAR ARQUIVO
    # ========================================================

    def inspect_file(self, args):

        path = self.get_path(args)

        target = self.workspace.resolve(path)

        if not target.is_file():
            return "Arquivo não encontrado."

        stat = target.stat()

        return (
            f"Arquivo: {target.name}\n"
            f"Caminho: {target.relative_to(self.workspace.root)}\n"
            f"Extensão: {target.suffix or 'Sem extensão'}\n"
            f"Tamanho: {stat.st_size} bytes\n"
            f"Diretório pai: {target.parent.relative_to(self.workspace.root)}"
        )
