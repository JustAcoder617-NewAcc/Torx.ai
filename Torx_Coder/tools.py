
"""
Sistema de ferramentas do Torx-Coder.

O método ``run_python`` executa arquivos Python existentes em um
subprocesso. Esse mecanismo e intencional e e a base da ferramenta
``run_python``, portanto nao pode ser removido sem prejudicar a
funcionalidade do agente. Os riscos associados (execucao de codigo no
workspace) sao mitigados da seguinte forma:

- Os comandos sao montados como uma lista de argumentos separados
  (``[sys.executable, "-I", <caminho>]``); nunca se usa ``shell=True``,
  o que evita injecao de comandos pelo shell.
- O caminho e resolvido e validado por ``Workspace.resolve()``, que
  rejeita caminhos fora da raiz do workspace (ataque de travessia de
  diretorio / path traversal).
- O diretorio de trabalho do subprocesso e confinado a
  ``self.workspace.root`` (``cwd``).
- O subprocesso e executado em modo isolado (``-I`` do Python), sem
  variáveis de ambiente do usuario nem acesso a scripts do site.
- Existe timeout de 20 segundos, evitando execucao indefinida.
- ``capture_output=True`` captura stdout/stderr sem escrevê-los no
  terminal do agente.
- Nao e um sandbox: codigo malicioso ainda pode ler/escrever arquivos
  dentro do workspace. A validacao de caminho limita o escopo ao
  workspace, nao ao sistema inteiro.

B404 (import subprocess) e B603 (subprocess.run) sao achados esperados e
documentados. A funcionalidade depende do subprocess e permanece
ativa.
"""
import subprocess
import sys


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
        # shell=False (default) evita injeção de shell; caminhos validados por Workspace.resolve().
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
                timeout=20,
                check=False,
            )

            return (
                f"SAÍDA:\n{result.stdout}\n"
                f"ERROS:\n{result.stderr}\n"
                f"EXIT CODE: {result.returncode}"
            )

        except subprocess.TimeoutExpired:
            return "Execução interrompida: limite de 20 segundos."
