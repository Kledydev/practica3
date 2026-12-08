"""Verifica embeddings y cuota gratuita de la clave de Gemini.

Uso: python scripts/check_embeddings.py <API_KEY>
"""
import json
import sys
import urllib.error
import urllib.request

BASE = "https://generativelanguage.googleapis.com/v1beta"


def embed(api_key: str, model: str, dims: int | None = None) -> None:
    url = f"{BASE}/models/{model}:embedContent"
    payload: dict = {
        "content": {"parts": [{"text": "Portoviejo es una ciudad de la provincia de Manabi, Ecuador."}]},
        "taskType": "RETRIEVAL_DOCUMENT",
    }
    if dims:
        payload["outputDimensionality"] = dims
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode())
        vector = data["embedding"]["values"]
        norm = sum(v * v for v in vector) ** 0.5
        print(
            f"OK  {model} dims={dims or 'default'} -> {len(vector)} dimensiones, "
            f"norma={norm:.4f}"
        )
    except urllib.error.HTTPError as exc:
        print(f"NO  {model} dims={dims or 'default'} -> HTTP {exc.code}: {exc.read().decode()[:200]}")
    except Exception as exc:
        print(f"NO  {model} -> {type(exc).__name__}: {exc}")


def check_billing(api_key: str) -> None:
    """Intenta consultar el estado de la cuota del proyecto."""
    for url in (
        f"{BASE}/models?pageSize=1",
        "https://generativelanguage.googleapis.com/v1beta/tunedModels?pageSize=1",
    ):
        req = urllib.request.Request(url, headers={"x-goog-api-key": api_key})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                resp.read()
        except urllib.error.HTTPError as exc:
            print(f"    quota-check {url.split('/')[-1][:20]} -> HTTP {exc.code}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python scripts/check_embeddings.py <API_KEY>")
        sys.exit(1)
    key = sys.argv[1].strip()
    print("Probando embeddings:")
    embed(key, "gemini-embedding-001")
    embed(key, "gemini-embedding-001", 768)
    embed(key, "gemini-embedding-2")
    embed(key, "gemini-embedding-2", 768)
    embed(key, "gemini-embedding-2-preview")
    print("Probando cuota:")
    check_billing(key)
