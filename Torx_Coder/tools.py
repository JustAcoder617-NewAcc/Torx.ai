
import subprocess
import sys

from pathlib import Path


class Tools:

    def __init__(self, workspace):
        self.workspace = workspace

    def execute(self, tool, args):

        if tool == "list_files":
            return self.workspace.list_files()

        elif tool == "read_file":
            return self.workspace.read(
                args["path"]
            )

        elif tool == "write_file":
            return self.workspace.write(
                args["path"],
                args["content"]
            )

        elif tool == "delete_file":
            return self.workspace.delete(
                args["path"]
            )

        elif tool == "run_python":
            return self.run_python(
                args["path"]
            )

        return "Ferramenta desconhecida."

    def run_python(self, path):

        target = self.workspace.resolve(path)

        if not target.is_file() or target.suffix != ".py":
            return "Somente arquivos Python existentes podem ser executados."

        # Execução isolada em subprocesso, mas NÃO é um sandbox.
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    str(target)
                ],
                cwd=self.workspace.root,
                capture_output=True,
                text=True,
                timeout=20
            )

            return (
                f"SAÍDA:\n{result.stdout}\n"
                f"ERROS:\n{result.stderr}\n"
                f"EXIT CODE: {result.returncode}"
            )

        except subprocess.TimeoutExpired:
            return "Execução interrompida: limite de 20 segundos."
