
import os

from dotenv import load_dotenv

from workspace import Workspace
from tools import Tools
from core import AgentCore
def main():

    load_dotenv()

    provider = os.getenv(
        "LLM_PROVIDER",
        "ollama"
    ).lower()

    if provider != "ollama":
        raise RuntimeError(
            f"Provedor não suportado: {provider}"
        )

    model = os.getenv(
        "LLM_MODEL",
        "qwen2.5-coder:7b"
    )

    base_url = os.getenv(
        "OLLAMA_BASE_URL",
        "http://localhost:11434"
    )

    max_iterations = int(
        os.getenv("MAX_ITERATIONS", "10")
    )

    temperature = float(
        os.getenv("TEMPERATURE", "0.2")
    )

    workspace = Workspace()

    tools = Tools(workspace)

    agent = AgentCore(
        model=model,
        base_url=base_url,
        tools=tools,
        max_iterations=max_iterations,
        temperature=temperature
    )

    print("\n==============================")
    print("       CODING AGENT")
    print("==============================")

    print(f"Provider: {provider}")
    print(f"Model: {model}")
    print(f"Workspace: {workspace.root}")

    print("\nDigite 'exit' para sair.")
    print("Digite '/clear' para limpar a conversa.")

    while True:

        try:

            prompt = input("\nVocê > ").strip()

            if not prompt:
                continue

            if prompt.lower() == "exit":
                break

            if prompt.lower() == "/clear":
                agent.messages = agent.messages[:1]
                print("[AGENT] Conversa limpa.")
                continue

            response = agent.chat(prompt)

            print(f"\nAGENT > {response}")

        except KeyboardInterrupt:
            print("\nEncerrando...")
            break

        except requests_error() as error:
            print(f"\n[ERRO] {error}")

        except Exception as error:
            print(f"\n[ERRO] {error}")


def requests_error():
    import requests
    return requests.exceptions.RequestException


if __name__ == "__main__":
    main()
