"""Verifica la codificacion UTF-8 de la respuesta del agente.

PowerShell muestra mal los acentos en la consola; este script comprueba los
bytes reales de la respuesta JSON para confirmar que la codificacion es
correcta de extremo a extremo.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings  # noqa: E402

URL = "http://127.0.0.1:8000/api/agent-preview"

payload = {
    "message": "Dime el clima actual de Portoviejo en grados Celsius.",
    "country_code": "EC",
    "country": "Ecuador",
    "region": "Manabí",
    "city": "Portoviejo",
}

request = urllib.request.Request(
    URL,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json; charset=utf-8"},
)

with urllib.request.urlopen(request, timeout=120) as response:
    raw = response.read()

print(f"codificacion de la cabecera: {response.headers.get('content-type')}")

texto = raw.decode("utf-8")
datos = json.loads(texto)

print("\n--- comprobacion de caracteres acentuados ---")
for palabra in ("Manabí", "°C", "clima"):
    print(f"  {'OK  ' if palabra in texto else 'FALLO'} contiene {palabra!r}")

print("\n--- respuesta del agente (decodificada en UTF-8) ---")
print(datos["content"][:400])

print("\n--- salida de la herramienta ---")
if datos["tool_calls"]:
    print(datos["tool_calls"][0]["output"][:200])
