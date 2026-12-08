"""Comprueba si una clave funciona contra la API de Gemini.

Uso: python scripts/check_gemini.py <API_KEY>
No imprime la clave, solo el resultado.
"""
import json
import sys
import urllib.error
import urllib.request

BASE = "https://generativelanguage.googleapis.com/v1beta"

MODELS = [
    "gemini-2.5-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
    "gemini-embedding-001",
    "gemini-embedding-2",
]


def probe_key(api_key: str) -> bool:
    """Valida la clave con una llamada mínima de generación."""
    for model in ("gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash-lite"):
        url = f"{BASE}/models/{model}:generateContent"
        body = json.dumps(
            {"contents": [{"parts": [{"text": "ping"}]}]}
        ).encode()
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "x-goog-api-key": api_key,
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode())
            text = payload["candidates"][0]["content"]["parts"][0].get("text", "")
            print(f"OK  la clave funciona con {model}. Respuesta: {text[:60]!r}")
            return True
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode()[:300]
            print(f"    {model} -> HTTP {exc.code}: {detail[:200]}")
            continue
        except Exception as exc:
            print(f"    {model} -> {type(exc).__name__}: {exc}")
            continue
    print("NO  ningun modelo respondio correctamente")
    return False


def list_models(api_key: str) -> None:
    """Lista los modelos visibles con esta clave."""
    url = f"{BASE}/models?pageSize=200"
    req = urllib.request.Request(url, headers={"x-goog-api-key": api_key})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode())
    except Exception as exc:
        print(f"    (no se pudo listar modelos: {type(exc).__name__})")
        return

    names = sorted(
        m["name"].replace("models/", "") for m in payload.get("models", [])
    )
    print(f"    Modelos visibles: {len(names)}")
    print("    --- modelos de texto ---")
    for n in names:
        if any(
            n.startswith(p)
            for p in ("gemini-", "gemma-", "text-embedding")
        ):
            print(f"      {n}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python scripts/check_gemini.py <API_KEY>")
        sys.exit(1)
    key = sys.argv[1].strip()
    print(f"Probando clave terminada en ...{key[-6:]} (longitud {len(key)})")
    if probe_key(key):
        print("Probando disponibilidad de modelos:")
        list_models(key)
