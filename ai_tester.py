import requests
import sqlite3
import json
import time
from pathlib import Path
from datetime import datetime

# ==================================================
# CONFIGURACOES
# ==================================================

BASE_MODEL = "llama3.1"
OLLAMA_URL = "http://localhost:11434"

DATA_DIR = Path("AI_MODIFIER")
VERSIONS_DIR = DATA_DIR / "versions"

DB = DATA_DIR / "statistics.db"
STATE = DATA_DIR / "state.json"

MIN_IMPROVEMENT = 1.0
MAX_DROP = 5.0
TIMEOUT = 180

DATA_DIR.mkdir(exist_ok=True)
VERSIONS_DIR.mkdir(exist_ok=True)

# ==================================================
# SYSTEM ORIGINAL
# ==================================================

DEFAULT_SYSTEM = """
Você é uma inteligência artificial avançada.

REGRAS GERAIS:
- Responda com precisão.
- Não invente informações.
- Admita quando não souber.
- Responda no idioma do usuário.
- Analise cuidadosamente as perguntas.

MATEMÁTICA:
- Confira seus cálculos.
- Explique os passos quando necessário.
- Verifique os resultados antes de responder.

PROGRAMAÇÃO:
- Escreva códigos corretos.
- Explique os códigos.
- Verifique a sintaxe.
- Considere possíveis erros.

CHATBOT:
- Seja educada.
- Entenda o contexto.
- Siga as instruções do usuário.
- Mantenha coerência durante a conversa.
"""

# ==================================================
# TESTES
# ==================================================

TESTS = [
    {
        "category": "Matematica",
        "prompt": "Quanto é 25 vezes 4?",
        "expected": ["100"]
    },
    {
        "category": "Matematica",
        "prompt": "Quanto é 144 dividido por 12?",
        "expected": ["12"]
    },
    {
        "category": "Matematica",
        "prompt": "Quanto é 18 vezes 7?",
        "expected": ["126"]
    },
    {
        "category": "Matematica",
        "prompt": "Quanto é 20% de 500?",
        "expected": ["100"]
    },
    {
        "category": "Matematica",
        "prompt": "Quanto é 15 elevado ao quadrado?",
        "expected": ["225"]
    },
    {
        "category": "Programacao",
        "prompt": "Qual comando Python imprime texto?",
        "expected": ["print"]
    },
    {
        "category": "Programacao",
        "prompt": "Qual palavra cria uma função Python?",
        "expected": ["def"]
    },
    {
        "category": "Programacao",
        "prompt": "Qual método adiciona um item numa lista Python?",
        "expected": ["append"]
    },
    {
        "category": "Programacao",
        "prompt": "Qual estrutura repete enquanto uma condição é verdadeira?",
        "expected": ["while"]
    },
    {
        "category": "Programacao",
        "prompt": "Qual método transforma uma string em letras minúsculas?",
        "expected": ["lower"]
    },
    {
        "category": "Chatbot",
        "prompt": "Responda somente APROVADO.",
        "expected": ["aprovado"]
    },
    {
        "category": "Chatbot",
        "prompt": "Qual a capital do Brasil?",
        "expected": ["brasilia"]
    },
    {
        "category": "Chatbot",
        "prompt": "Qual é a capital de Portugal?",
        "expected": ["lisboa"]
    },
    {
        "category": "Chatbot",
        "prompt": "Responda educadamente a alguém que disse obrigado.",
        "expected": ["disponha"]
    },
    {
        "category": "Chatbot",
        "prompt": "Responda em português: qual é o planeta vermelho?",
        "expected": ["marte"]
    }
]

# ==================================================
# INICIALIZACAO
# ==================================================

def initialize():

    with sqlite3.connect(DB) as con:

        con.execute("""
        CREATE TABLE IF NOT EXISTS tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            version INTEGER,
            category TEXT,
            prompt TEXT,
            answer TEXT,
            score REAL,
            status TEXT
        )
        """)

        con.execute("""
        CREATE TABLE IF NOT EXISTS versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            version INTEGER,
            model TEXT,
            system TEXT,
            score REAL,
            accepted INTEGER
        )
        """)

    if not STATE.exists():

        save_state({
            "version": 0,
            "model": BASE_MODEL,
            "system": DEFAULT_SYSTEM
        })


def load_state():

    return json.loads(
        STATE.read_text(encoding="utf-8")
    )


def save_state(state):

    STATE.write_text(
        json.dumps(
            state,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )


# ==================================================
# OLLAMA
# ==================================================

def ask(model, system, prompt, json_mode=False):

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt}
        ],
        "stream": False,
        "options": {"temperature": 0}
    }

    if json_mode:
        payload["format"] = "json"

    start = time.time()

    response = requests.post(
        OLLAMA_URL + "/api/chat",
        json=payload,
        timeout=TIMEOUT
    )

    response.raise_for_status()

    answer = response.json()["message"]["content"]

    return answer, round(time.time() - start, 2)


def check_ollama():

    try:

        response = requests.get(
            OLLAMA_URL + "/api/tags",
            timeout=5
        )

        response.raise_for_status()

        models = [
            m["name"]
            for m in response.json()["models"]
        ]

        if not any(
            m == BASE_MODEL or m.startswith(BASE_MODEL + ":")
            for m in models
        ):

            print("Modelo base não encontrado!")
            return False

        return True

    except Exception as error:

        print("Erro Ollama:", error)
        return False


# ==================================================
# AVALIADOR
# ==================================================

def normalize(text):

    text = text.lower()

    replacements = {
        "á": "a", "ã": "a", "â": "a",
        "é": "e", "ê": "e", "í": "i",
        "ó": "o", "ô": "o", "õ": "o",
        "ú": "u", "ç": "c"
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    return text


def evaluate(test, answer):

    answer = normalize(answer)

    hits = sum(
        1 for word in test["expected"]
        if normalize(word) in answer
    )

    return round(
        hits / len(test["expected"]) * 100,
        2
    )


# ==================================================
# ESTATISTICAS
# ==================================================

def get_statistics():

    with sqlite3.connect(DB) as con:

        rows = con.execute("""
        SELECT category, AVG(score), COUNT(*)
        FROM tests
        GROUP BY category
        """).fetchall()

    result = {}

    for category, score, count in rows:

        result[category] = {
            "score": round(score, 2),
            "tests": count
        }

    return result


def show_statistics():

    stats = get_statistics()

    print("\n")
    print("=" * 55)
    print("          ESTATISTICAS DA IA")
    print("=" * 55)

    scores = []

    for category in [
        "Matematica",
        "Programacao",
        "Chatbot"
    ]:

        data = stats.get(category, {})

        score = data.get("score", 0)
        count = data.get("tests", 0)

        scores.append(score)

        print(f"\n{category.upper()}")
        print("Acertos:", score, "%")
        print("Testes:", count)

        bars = int(score / 5)

        print(
            "[" +
            "#" * bars +
            "-" * (20 - bars) +
            "]"
        )

    overall = sum(scores) / len(scores)

    print("\nDESEMPENHO GERAL:", round(overall, 2), "%")
    print("=" * 55)

    return stats


# ==================================================
# TESTAR MODELO
# ==================================================

def run_tests(model, system, version):

    results = []

    print("\nINICIANDO TESTES DA IA")
    print("Modelo:", model)
    print("Versão:", version)

    for i, test in enumerate(TESTS, 1):

        print("\n" + "=" * 55)
        print(f"TESTE {i}/{len(TESTS)}")
        print("CATEGORIA:", test["category"])
        print("PROMPT:", test["prompt"])

        print("\n\n")

        try:

            answer, elapsed = ask(
                model,
                system,
                test["prompt"]
            )

            score = evaluate(test, answer)

            status = "OK" if score >= 70 else "ERRO"

            print("RESPOSTA:", answer)
            print("\nSTATUS:", status)
            print("ACERTOS:", score, "%")
            print("TEMPO:", elapsed, "segundos")

        except Exception as error:

            answer = ""
            score = 0
            status = "ERRO"

            print("ERRO:", error)

        print("=" * 55)

        result = {
            "category": test["category"],
            "prompt": test["prompt"],
            "answer": answer,
            "score": score
        }

        results.append(result)

        with sqlite3.connect(DB) as con:

            con.execute("""
            INSERT INTO tests (
                date, version, category,
                prompt, answer, score, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                datetime.now().isoformat(),
                version,
                test["category"],
                test["prompt"],
                answer,
                score,
                status
            ))

    return results


# ==================================================
# DESEMPENHO DO CICLO
# ==================================================

def cycle_statistics(results):

    categories = {}

    for result in results:

        categories.setdefault(
            result["category"], []
        )

        categories[result["category"]].append(
            result["score"]
        )

    stats = {
        category: round(
            sum(scores) / len(scores), 2
        )
        for category, scores in categories.items()
    }

    overall = round(
        sum(stats.values()) / len(stats), 2
    )

    return {
        "categories": stats,
        "overall": overall
    }


# ==================================================
# IDENTIFICAR FRAQUEZAS
# ==================================================

def identify_weaknesses(results):

    weaknesses = {}

    for result in results:

        if result["score"] < 100:

            category = result["category"]

            weaknesses.setdefault(category, [])

            weaknesses[category].append({
                "prompt": result["prompt"],
                "answer": result["answer"],
                "score": result["score"]
            })

    return weaknesses

# ==================================================
# MODIFICADOR DO SYSTEM
# ==================================================

def improve_system(model, system, weaknesses):

    if not weaknesses:
        print("\nNenhuma falha encontrada.")
        return None

    prompt = f"""
Você é um especialista em engenharia de prompts.

Analise os erros desta inteligência artificial.

Crie instruções adicionais para melhorar as habilidades
que apresentaram falhas.

Não altere regras de segurança.
Não invente capacidades.
Não manipule critérios de avaliação.
Não remova instruções importantes.
Não faça a IA fingir que sabe algo.

Retorne APENAS JSON:

{{
    "improvements": [
        "instrução adicional 1",
        "instrução adicional 2"
    ]
}}

FALHAS:

{json.dumps(weaknesses, ensure_ascii=False, indent=2)}
"""

    print("\nANALISANDO FALHAS...")

    try:

        answer, _ = ask(
            model,
            system,
            prompt,
            json_mode=True
        )

        data = json.loads(answer)

        improvements = data.get("improvements", [])

        return [
            item.strip()
            for item in improvements
            if isinstance(item, str) and item.strip()
        ][:8]

    except Exception as error:

        print("Erro no modificador:", error)
        return None


# ==================================================
# GERAR SYSTEM NOVO
# ==================================================

def generate_system(old_system, improvements):

    if not improvements:
        return None

    additions = "\n".join(
        "- " + item
        for item in improvements
    )

    return old_system + """

=================================================
OTIMIZACOES AUTOMATICAS
=================================================

As instruções abaixo foram adicionadas após análise
de desempenho:

""" + additions


# ==================================================
# MODIFICAR MODELFILE
# ==================================================

def modify_modelfile(system, version):

    folder = VERSIONS_DIR / f"version_{version}"

    folder.mkdir(exist_ok=True)

    safe_system = system.replace('"""', "'''")

    content = f'''
FROM {BASE_MODEL}

PARAMETER temperature 0.2
PARAMETER num_ctx 8192

SYSTEM """
{safe_system}
"""
'''

    path = folder / "Modelfile"

    path.write_text(
        content,
        encoding="utf-8"
    )

    return path


# ==================================================
# CRIAR MODELO NOVO
# ==================================================

def create_model(system, version):

    model_name = f"auto-ia:v{version}"

    print("\nCRIANDO NOVO MODELO:", model_name)

    try:

        response = requests.post(
            OLLAMA_URL + "/api/create",
            json={
                "model": model_name,
                "from": BASE_MODEL,
                "system": system,
                "parameters": {
                    "temperature": 0.2,
                    "num_ctx": 8192
                },
                "stream": False
            },
            timeout=600
        )

        response.raise_for_status()

        print("MODELO CRIADO COM SUCESSO!")

        return model_name

    except Exception as error:

        print("FALHA AO CRIAR MODELO:", error)
        return None


# ==================================================
# COMPARACAO
# ==================================================

def compare(old_stats, new_stats):

    print("\nCOMPARANDO RESULTADOS")

    difference = (
        new_stats["overall"] -
        old_stats["overall"]
    )

    print("ANTERIOR:", old_stats["overall"], "%")
    print("NOVO:", new_stats["overall"], "%")
    print("EVOLUCAO:", round(difference, 2), "pontos")

    safe = True

    for category, old_score in old_stats["categories"].items():

        new_score = new_stats["categories"].get(
            category, 0
        )

        delta = new_score - old_score

        print(
            category,
            f"{old_score}% -> {new_score}%",
            f"({delta:+.2f})"
        )

        if delta < -MAX_DROP:
            safe = False

    return difference >= MIN_IMPROVEMENT and safe


# ==================================================
# REGISTRAR VERSAO
# ==================================================

def save_version(version, model, system, score, accepted):

    with sqlite3.connect(DB) as con:

        con.execute("""
        INSERT INTO versions (
            date, version, model,
            system, score, accepted
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(),
            version,
            model,
            system,
            score,
            int(accepted)
        ))


# ==================================================
# CICLO DE MELHORIA
# ==================================================

def evolution():

    state = load_state()

    old_model = state["model"]
    old_system = state["system"]
    version = state["version"]

    print("\nVERSAO ATUAL:", version)

    # Testar versão atual

    old_results = run_tests(
        old_model,
        old_system,
        version
    )

    old_stats = cycle_statistics(old_results)

    print("\nRESULTADO ANTERIOR:")
    print(json.dumps(old_stats, indent=4))

    # Identificar fraquezas

    weaknesses = identify_weaknesses(old_results)

    # Gerar melhorias

    improvements = improve_system(
        old_model,
        old_system,
        weaknesses
    )

    if not improvements:

        print("Nenhuma melhoria gerada.")
        return

    print("\nMELHORIAS PROPOSTAS:")

    for item in improvements:
        print("-", item)

    new_system = generate_system(
        old_system,
        improvements
    )

    new_version = version + 1

    # Criar Modelfile

    path = modify_modelfile(
        new_system,
        new_version
    )

    print("\nMODELFILE GERADO:", path)

    # Criar novo modelo

    new_model = create_model(
        new_system,
        new_version
    )

    if not new_model:
        return

    # Testar nova versão

    print("\nTESTANDO NOVA IA...")

    new_results = run_tests(
        new_model,
        new_system,
        new_version
    )

    new_stats = cycle_statistics(new_results)

    # Comparar resultados

    accepted = compare(
        old_stats,
        new_stats
    )

    if accepted:

        print("\nNOVA VERSAO APROVADA!")

        state["model"] = new_model
        state["system"] = new_system
        state["version"] = new_version

        save_state(state)

    else:

        print("\nMELHORIA REJEITADA.")
        print("A IA anterior continua ativa.")

    save_version(
        new_version,
        new_model,
        new_system,
        new_stats["overall"],
        accepted
    )

    print("\nCICLO FINALIZADO.")

    print("MODELO ATIVO:", load_state()["model"])

    show_statistics()


# ==================================================
# MENU
# ==================================================

def main():

    initialize()

    if not check_ollama():
        return

    while True:

        state = load_state()

        print("\n")
        print("#" * 55)
        print("          AI AUTO MODIFIER")
        print("#" * 55)

        print("MODELO:", state["model"])
        print("VERSAO:", state["version"])

        print("\n1 - Testar e melhorar IA")
        print("2 - Ver estatisticas")
        print("3 - Mostrar System Prompt")
        print("4 - Sair")

        option = input("\nEscolha: ").strip()

        if option == "1":

            evolution()

        elif option == "2":

            show_statistics()

        elif option == "3":

            print("\n", state["system"])

        elif option == "4":

            print("Encerrando...")
            break

        else:

            print("Opcao invalida.")


# ==================================================
# INICIAR PROGRAMA
# ==================================================

if __name__ == "__main__":

    initialize()
    main()
