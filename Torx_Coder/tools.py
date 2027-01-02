
"""
Sistema de ferramentas do Torx-Coder.

As ferramentas permitem:
- Listar arquivos.
- Ler arquivos.
- Criar, editar e excluir arquivos.
- Buscar arquivos por nome.
- Buscar conteúdo dentro dos arquivos.
- Inspecionar diretórios e arquivos.
- Verificar a sintaxe de arquivos Python.
- Pesquisar informações na internet.

Todas as operações de arquivos passam pelo Workspace.
"""

import socket
import warnings
from pathlib import Path


class Tools:

    # Tempo máximo de uma busca: uma ferramenta de rede não pode travar o loop
    # do agente por mais tempo que isso.
    WEB_SEARCH_TIMEOUT = 8

    # Um trecho de resultado longo ocupa o orçamento de contexto do agente sem
    # acrescentar informação: a descrição é cortada antes de voltar ao modelo.
    WEB_SEARCH_MAX_DESCRIPTION_CHARS = 300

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

            elif tool == "edit_file":
                return self.edit_file(args)

            elif tool == "delete_file":
                return self.delete_file(args)

            elif tool == "search_files":
                return self.search_files(args)

            elif tool == "search_content":
                return self.search_content(args)

            elif tool == "web_search":
                return self.web_search(args)

            elif tool == "list_directory":
                return self.list_directory(args)

            elif tool == "inspect_file":
                return self.inspect_file(args)

            elif tool == "check_python":
                return self.check_python(args)

            elif tool == "run_python":
                return (
                    "Erro: a execução de Python está desativada "
                    "por motivos de segurança."
                )

            elif tool == "create_directory":
                return self.create_directory(args)

            elif tool == "rename_file":
                return self.rename_file(args)

            elif tool == "copy_file":
                return self.copy_file(args)

            elif tool == "move_file":
                return self.move_file(args)

            elif tool == "read_lines":
                return self.read_lines(args)

            elif tool == "tree_directory":
                return self.tree_directory(args)

            elif tool == "get_file_info":
                return self.get_file_info(args)

            elif tool == "get_file_hash":
                return self.get_file_hash(args)

            elif tool == "compare_files":
                return self.compare_files(args)

            elif tool == "count_lines":
                return self.count_lines(args)

            return f"Erro: ferramenta desconhecida: {tool}"

        except (ValueError, TypeError, PermissionError, OSError) as error:
            return f"Erro: ferramenta {tool}: {error}"

        except Exception as error:  # noqa: BLE001 - uma ferramenta nunca pode derrubar o loop do agente
            return (
                f"Error: Unexpected failure while executing {tool}: "
                f"{type(error).__name__}."
            )
        except Exception:  # noqa: BLE001 - falha inesperada volta ao modelo
            return f"Erro: falha inesperada ao executar {tool}."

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
            raise TypeError("O conteúdo precisa ser texto.")

        return self.workspace.write(path, content)

    # ========================================================
    # EDITAR ARQUIVO
    # ========================================================

    def edit_file(self, args):

        path = self.get_path(args)
        old_string = args.get("old_string")
        new_string = args.get("new_string")
        replace_all = args.get("replace_all", False)

        if not isinstance(old_string, str) or not old_string:
            raise ValueError(
                "O argumento old_string é obrigatório."
            )

        if not isinstance(new_string, str):
            raise TypeError("new_string precisa ser texto.")

        if not isinstance(replace_all, bool):
            raise TypeError("replace_all precisa ser booleano.")

        return self.workspace.edit(
            path,
            old_string,
            new_string,
            replace_all
        )

    # ========================================================
    # VERIFICAR SINTAXE PYTHON
    # ========================================================

    def check_python(self, args):

        path = self.get_path(args)
        target = self.workspace.resolve(path)

        if not target.is_file():
            return "Erro: arquivo não encontrado."

        if target.suffix.lower() != ".py":
            raise ValueError(
                "Somente arquivos Python (.py) podem ser verificados."
            )

        try:
            content = self.workspace.read_text(path)

        except FileNotFoundError:
            return "Erro: arquivo não encontrado."

        content = content.removeprefix("\ufeff")

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                compile(content, path, "exec")

        except (SyntaxError, ValueError) as error:

            if isinstance(error, SyntaxError):

                parts = [
                    f"Erro: sintaxe inválida: {error.msg}"
                ]

                if error.lineno is not None:
                    parts.append(f"Linha: {error.lineno}")

                if error.offset is not None:
                    parts.append(f"Coluna: {error.offset}")

                if error.text:
                    parts.append(f"Código: {error.text.strip()}")

                return "\n".join(parts)

            return f"Erro: sintaxe inválida: {error}"

        return f"Sintaxe válida: {path}"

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

        if not isinstance(query, str) or not query.strip():
            raise ValueError("O argumento query é obrigatório.")

        extensions = args.get("extensions", [])

        if not isinstance(extensions, list):
            raise TypeError("extensions precisa ser uma lista.")

        if not all(isinstance(ext, str) for ext in extensions):
            raise TypeError("Todas as extensões precisam ser texto.")

        normalized_extensions = set()

        for extension in extensions:

            normalized = extension.strip().lower()

            if not normalized:
                continue

            if not normalized.startswith("."):
                normalized = f".{normalized}"

            normalized_extensions.add(normalized)

        results = []
        files = self.workspace.list_files()

        for relative in files:

            if len(results) >= 100:
                break

            path = Path(relative)

            if (
                normalized_extensions
                and path.suffix.lower() not in normalized_extensions
            ):
                continue

            try:
                content = self.workspace.read_text(relative)

            except (ValueError, PermissionError, OSError):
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

        if not results:
            return "Nenhuma ocorrência encontrada."

        return "\n".join(results)

    # ========================================================
    # PESQUISAR NA INTERNET
    # ========================================================

    def web_search(self, args):

        # Import tardio: o Torx-Code precisa continuar funcionando (com as
        # ferramentas de arquivo) em máquinas onde o pacote de busca não existe.
        # O ddgs é opcional no ambiente: sem ele a ferramenta precisa dizer o
        # que falta, em vez de cair no "falha inesperada" do executor.
        try:
            from ddgs import DDGS
            from ddgs.exceptions import (
                DDGSException,
                RatelimitException,
                TimeoutException,
            )
        except ImportError:
            return (
                "Error: Web search is unavailable: the 'ddgs' package "
                "is not installed."
                "Erro: a busca na internet requer o pacote ddgs "
                "(instale com: pip install ddgs)."
            )

        query = args.get("query")

        if not isinstance(query, str) or not query.strip():
            return "Erro: o termo de busca é obrigatório."

        max_results = args.get("max_results", 5)

        if isinstance(max_results, bool) or not isinstance(max_results, int):
            return "Error: max_results must be an integer."
        if type(max_results) is not int:
            return "Erro: max_results precisa ser um inteiro."

        if not 1 <= max_results <= 10:
            return "Erro: max_results precisa estar entre 1 e 10."

        try:

            with DDGS(timeout=self.WEB_SEARCH_TIMEOUT) as ddgs:
            connection = socket.create_connection(
                ("1.1.1.1", 443),
                timeout=3
            )

            connection.close()

        except (OSError, TimeoutError):

            return (
                "Erro: nenhuma conexão com a internet detectada. "
                "Verifique sua conexão de rede e tente novamente."
            )

        try:

            with DDGS(timeout=8) as ddgs:

                results = list(
                    ddgs.text(
                        query.strip(),
                        max_results=max_results
                    )
                )

            # Um item fora do formato esperado não pode descartar a busca
            # inteira: as entradas válidas continuam sendo devolvidas.
            results = [item for item in results if isinstance(item, dict)]

            if not results:
                return "Nenhum resultado de busca encontrado."

            output = []

            for index, result in enumerate(results, start=1):

                title = result.get("title") or "Sem título"
                url = result.get("href") or "URL indisponível"
                description = (
                    result.get("body")
                    or "Sem descrição"
                )

                output.append(
                    f"Resultado {index}\n"
                    f"Título: {title}\n"
                    f"URL: {url}\n"
                    f"Descrição: {description}\n"
                )

            return "\n".join(output)

        except RatelimitException:
            return (
                "Erro: limite de buscas excedido. "
                "Aguarde antes de tentar novamente."
            )

        except TimeoutException:
            return (
                "Erro: a busca na internet excedeu o tempo limite. "
                "Tente novamente."
            )

        except DDGSException:
            return (
                "Error: The web search service is currently unavailable."
                "Erro: o serviço de busca está indisponível no momento. "
                "Tente novamente mais tarde."
            )

        except (ConnectionError, OSError):
            return (
                "Erro: não foi possível conectar ao serviço de busca. "
                "Verifique sua conexão com a internet."
            )

        except Exception:  # noqa: BLE001 - o cliente de busca levanta os próprios erros de transporte
            return "Error: An unexpected error occurred during web search."

        if not results:
            return "No search results found."

        output = []

        for index, result in enumerate(results, start=1):

            title = self._clip_text(result.get("title"), "Untitled")
            url = self._clip_text(result.get("href"), "URL unavailable")
            description = self._clip_text(
                result.get("body"),
                "No description available"
        except Exception:  # noqa: BLE001 - falha externa não derruba a ferramenta

            return (
                "Erro: falha inesperada durante a busca na internet."
            )

            output.append(
                f"Result {index}\n"
                f"Title: {title}\n"
                f"URL: {url}\n"
                f"Description: {description}"
            )

        return "\n\n".join(output)

    def _clip_text(self, value, fallback, limit=None):
        if limit is None:
            limit = self.WEB_SEARCH_MAX_DESCRIPTION_CHARS

        if not isinstance(value, str) or not value.strip():
            return fallback

        text = " ".join(value.split())

        if len(text) <= limit:
            return text

        return text[:limit].rstrip() + "..."

    # ========================================================
    # LISTAR DIRETÓRIO
    # ========================================================

    def list_directory(self, args):

        path = args.get("path", ".")

        if not isinstance(path, str):
            raise TypeError("Caminho de diretório inválido.")

        if path in (".", "./"):
            target = self.workspace.root
        else:
            target = self.workspace.resolve(path)

        if not target.is_dir():
            return "Erro: diretório não encontrado."

        entries = []
        excluded = {
            name.lower()
            for name in self.workspace.EXCLUDED
        }

        for item in sorted(
            target.iterdir(),
            key=lambda p: p.name.lower()
        ):

            if item.is_symlink():
                continue

            if item.name.lower() in excluded:
                continue

            try:

                relative = item.relative_to(
                    self.workspace.root
                ).as_posix()

                if self.workspace.is_sensitive(item):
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
            return "Erro: arquivo não encontrado."

        stat = target.stat()

        relative = target.relative_to(
            self.workspace.root
        ).as_posix()

        parent = target.parent.relative_to(
            self.workspace.root
        ).as_posix()

        return (
            f"Arquivo: {target.name}\n"
            f"Caminho: {relative}\n"
            f"Extensão: {target.suffix or 'Sem extensão'}\n"
            f"Tamanho: {stat.st_size} bytes\n"
            f"Diretório pai: {parent}"
        )

    # ========================================================
    # CRIAR DIRETÓRIO
    # ========================================================

    def create_directory(self, args):

        path = self.get_path(args)

        return self.workspace.create_directory(path)

    # ========================================================
    # RENOMEAR ARQUIVO
    # ========================================================

    def rename_file(self, args):

        path = self.get_path(args)
        new_path = args.get("new_path")

        if not isinstance(new_path, str) or not new_path.strip():
            raise ValueError("O argumento new_path é obrigatório.")

        return self.workspace.rename_file(path, new_path)

    # ========================================================
    # COPIAR ARQUIVO
    # ========================================================

    def copy_file(self, args):

        path = self.get_path(args)
        destination = args.get("destination")

        if not isinstance(destination, str) or not destination.strip():
            raise ValueError("O argumento destination é obrigatório.")

        return self.workspace.copy_file(path, destination)

    # ========================================================
    # MOVER ARQUIVO
    # ========================================================

    def move_file(self, args):

        path = self.get_path(args)
        destination = args.get("destination")

        if not isinstance(destination, str) or not destination.strip():
            raise ValueError("O argumento destination é obrigatório.")

        return self.workspace.move_file(path, destination)

    # ========================================================
    # LER LINHAS
    # ========================================================

    def read_lines(self, args):

        path = self.get_path(args)

        start = args.get("start", 1)
        end = args.get("end")

        return self.workspace.read_lines(path, start, end)

    # ========================================================
    # ÁRVORE DE DIRETÓRIOS
    # ========================================================

    def tree_directory(self, args):

        path = args.get("path", ".")

        if not isinstance(path, str):
            raise TypeError("Caminho de diretório inválido.")

        max_depth = args.get("max_depth", 5)

        return self.workspace.tree_directory(path, max_depth)

    # ========================================================
    # INFORMAÇÕES DO ARQUIVO
    # ========================================================

    def get_file_info(self, args):

        path = self.get_path(args)

        return self.workspace.get_file_info(path)

    # ========================================================
    # HASH DO ARQUIVO
    # ========================================================

    def get_file_hash(self, args):

        path = self.get_path(args)

        return self.workspace.get_file_hash(path)

    # ========================================================
    # COMPARAR ARQUIVOS
    # ========================================================

    def compare_files(self, args):

        path1 = args.get("path1")
        path2 = args.get("path2")

        if not isinstance(path1, str) or not path1.strip():
            raise ValueError("O argumento path1 é obrigatório.")

        if not isinstance(path2, str) or not path2.strip():
            raise ValueError("O argumento path2 é obrigatório.")

        return self.workspace.compare_files(path1, path2)

    # ========================================================
    # CONTAR LINHAS
    # ========================================================

    def count_lines(self, args):

        path = self.get_path(args)

        return self.workspace.count_lines(path)
