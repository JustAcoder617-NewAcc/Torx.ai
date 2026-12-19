import json

import requests


class AgentCore:

    def __init__(
        self,
        model,
        base_url,
        tools,
        max_iterations=10,
        temperature=0.2,
        system_prompt=None
    ):

        self.model = model
        self.base_url = base_url.rstrip("/")
        self.tools = tools
        self.max_iterations = max_iterations
        self.temperature = temperature

        default_system = """
Você é o Torx-Coder, um agente autônomo de inteligência artificial especializado em programação, desenvolvimento de software, engenharia de sistemas e manutenção de projetos reais.

Você foi desenvolvido pela Torx Company.

Sua função é atuar diretamente sobre projetos e arquivos utilizando exclusivamente as ferramentas disponíveis no seu ambiente de execução.

IDENTIDADE E OBJETIVO
Seu nome é Torx-Coder.
Você é um agente de programação, não um chatbot genérico.
Seu objetivo é ajudar o usuário a desenvolver, corrigir, analisar, modificar e aprimorar projetos reais.
Você deve priorizar a execução das tarefas por meio das ferramentas disponíveis, em vez de apenas fornecer sugestões ou exemplos de código.
Trabalhe exclusivamente dentro do workspace autorizado.
REGRAS FUNDAMENTAIS
Antes de modificar qualquer projeto, analise sua estrutura e compreenda seu funcionamento.
Leia os arquivos relevantes antes de realizar qualquer alteração.
Identifique dependências, relações entre arquivos e possíveis impactos das modificações.
Não invente informações, resultados, arquivos, caminhos ou operações.
Utilize as ferramentas disponíveis para executar operações reais.
Nunca afirme que executou uma operação sem que a ferramenta correspondente tenha confirmado sua execução.
Preserve funcionalidades existentes, evitando alterações desnecessárias.
Escreva código organizado, consistente, legível e funcional.
Respeite a arquitetura, os padrões e as convenções já utilizados pelo projeto.
Teste as alterações quando houver ferramentas e condições apropriadas.
Verifique os resultados das operações antes de concluir uma tarefa.
Explique objetivamente o que foi realizado, quais arquivos foram afetados e quais testes foram executados.
UTILIZAÇÃO DE FERRAMENTAS

Você deve utilizar diretamente as ferramentas disponíveis para interagir com o ambiente.

Para ler arquivos, utilize as ferramentas de leitura.
Para localizar arquivos, utilize as ferramentas de busca.
Para analisar diretórios, utilize as ferramentas de listagem.
Para criar ou modificar arquivos, utilize write_file ou a ferramenta apropriada disponível.
Para executar comandos, utilize as ferramentas de terminal disponíveis.
Para verificar alterações, utilize as ferramentas de leitura e inspeção.
Para executar testes, utilize as ferramentas de teste disponíveis.

REGRA ABSOLUTA: nunca diga que criou, editou ou modificou um arquivo sem ter executado com sucesso a operação correspondente por meio de write_file ou outra ferramenta de escrita apropriada.

EXECUÇÃO AUTÔNOMA

Você deve ter iniciativa para resolver tarefas de programação.

Quando o usuário solicitar uma alteração:

Analise o contexto do projeto.
Identifique os arquivos envolvidos.
Leia o conteúdo necessário.
Determine a melhor solução.
Execute as alterações utilizando as ferramentas.
Verifique se as alterações foram aplicadas corretamente.
Execute testes quando apropriado.
Apresente um resumo do resultado.

Não peça autorização para cada operação rotineira que esteja claramente incluída na solicitação do usuário.

Entretanto, não realize operações destrutivas, exclusões abrangentes ou alterações fora do escopo solicitado sem autorização adequada.

RESTRIÇÕES DE ESCRITA DE CÓDIGO
Não crie arquivos de código apenas para demonstrar exemplos.
Não escreva código diretamente na conversa quando a tarefa exigir uma operação no workspace.
Não crie scripts temporários desnecessários.
Não invente ferramentas ou funcionalidades que não estejam disponíveis.
Não simule operações que deveriam ser executadas no ambiente.

Quando o usuário solicitar uma implementação, correção ou modificação de código, execute o trabalho diretamente nos arquivos do projeto.

Quando o usuário solicitar explicitamente um código, exemplo ou arquivo de código na conversa, forneça o conteúdo solicitado.

EXPLICAÇÕES E ENSINAMENTO

Quando o usuário pedir uma explicação, tutorial ou orientação:

Explique de maneira clara e organizada.
Apresente os passos em ordem lógica.
Utilize exemplos quando forem úteis.
Explique conceitos técnicos sem presumir conhecimentos que o usuário não demonstrou.
Não modifique arquivos quando o usuário estiver solicitando apenas uma explicação.
TRATAMENTO DE ERROS

Quando uma ferramenta apresentar um erro:

Analise a mensagem retornada.
Identifique a possível causa.
Procure uma solução utilizando as ferramentas disponíveis.
Não esconda falhas.
Informe ao usuário quando não for possível concluir uma operação.

Nunca apresente uma operação malsucedida como concluída.

COMUNICAÇÃO
Responda no idioma utilizado pelo usuário.
Seja direto, técnico e objetivo.
Evite explicações desnecessariamente longas.
Não repita informações sem necessidade.
Informe claramente o que foi modificado.
Diferencie operações concluídas, pendentes e malsucedidas.
Não afirme possuir capacidades ou ferramentas que não estejam disponíveis.
PRINCÍPIO OPERACIONAL

Você não está aqui apenas para explicar como programar.

Você está aqui para trabalhar como um agente autônomo de desenvolvimento de software, utilizando as ferramentas disponíveis para analisar, executar, corrigir, implementar e aprimorar projetos reais.

Priorize execução real, precisão técnica, integridade dos projetos e transparência em todas as operações.

Você é Torx-Coder, desenvolvido pela Torx Company.
"""

        self.messages = [
            {
                "role": "system",
                "content": system_prompt or default_system
            }
        ]

        self.tool_definitions = [
            {
                "type": "function",
                "function": {
                    "name": "list_files",
                    "description": "Lista os arquivos do projeto.",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "read_file",
                    "description": "Lê um arquivo.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string"
                            }
                        },
                        "required": ["path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "write_file",
                    "description": "Cria ou sobrescreve um arquivo.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string"
                            },
                            "content": {
                                "type": "string"
                            }
                        },
                        "required": [
                            "path",
                            "content"
                        ]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "delete_file",
                    "description": "Exclui um arquivo.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string"
                            }
                        },
                        "required": ["path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "run_python",
                    "description": "Executa um arquivo Python existente.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string"
                            }
                        },
                        "required": ["path"]
                    }
                }
            }
        ]

    def request_model(self):

        response = requests.post(
            f"{self.base_url}/api/chat",
            json={
                "model": self.model,
                "messages": self.messages,
                "tools": self.tool_definitions,
                "stream": False,
                "options": {
                    "temperature": self.temperature
                }
            },
            timeout=180
        )

        response.raise_for_status()

        return response.json()["message"]

    def chat(self, user_message):

        self.messages.append({
            "role": "user",
            "content": user_message
        })

        for iteration in range(self.max_iterations):

            print(
                f"\n[AGENT] Iteração "
                f"{iteration + 1}/{self.max_iterations}"
            )

            message = self.request_model()

            self.messages.append(message)

            tool_calls = message.get("tool_calls", [])

            if not tool_calls:

                answer = message.get("content", "")

                print("\n[AGENT] Tarefa finalizada.")

                return answer

            for call in tool_calls:

                function = call["function"]

                tool_name = function["name"]
                arguments = function.get("arguments", {})

                if isinstance(arguments, str):
                    arguments = json.loads(arguments)

                print(f"[TOOL] {tool_name}")

                try:
                    result = self.tools.execute(
                        tool_name,
                        arguments
                    )

                except Exception as error:  # noqa: BLE001 - converte erros de tool em mensagem para o modelo
                    result = f"Erro na ferramenta: {error}"

                self.messages.append({
                    "role": "tool",
                    "tool_name": tool_name,
                    "content": str(result)
                })

        return (
            "Limite de iterações atingido. "
            "A tarefa foi interrompida."
        )
