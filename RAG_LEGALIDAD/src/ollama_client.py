import requests
from config import OLLAMA_URL, CHAT_MODEL, EMBED_MODEL

def check_ollama():
    r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=10)
    r.raise_for_status()
    return r.json().get("models", [])

def embed_texts(texts):
    # Endpoint actual de embeddings de Ollama.
    r = requests.post(f"{OLLAMA_URL}/api/embed",
                      json={"model": EMBED_MODEL, "input": texts}, timeout=240)
    r.raise_for_status()
    return r.json()["embeddings"]


def generate_answer(prompt):
    r = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": CHAT_MODEL,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": {
                "temperature": 0.1,
                "num_predict": 1200,
                "num_ctx": 8192
            }
        },
        timeout=240
    )

    r.raise_for_status()

    data = r.json()

    return data.get("message", {}).get(
        "content",
        "Ollama no generó contenido."
    )
