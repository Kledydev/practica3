"""Comprueba que la vista previa del agente esta protegida.

Con `ENABLE_AGENT_PREVIEW=false` el endpoint debe devolver 404, no 403:
así ni siquiera se revela que existe. Con la bandera activa, responde 200.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

PORT = 0
BASE = ""


def find_free_port() -> int:
    """Reserva un puerto libre del sistema operativo.

    En Windows los puertos usedos quedan en TIME_WAIT y fallar al fijarlos
    a mano daria falsos negativos en la prueba.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def call_preview(path: str = "/api/agent-preview") -> int:
    """Llama al endpoint y devuelve el codigo de estado."""
    payload = {"message": "Hola", "country": "Ecuador", "city": "Portoviejo"}
    request = urllib.request.Request(
        f"{BASE}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except Exception as exc:
        return f"ERROR {type(exc).__name__}: {exc}"


def start_server(env_extra: dict[str, str]) -> subprocess.Popen:
    """Arranca uvicorn con las variables de entorno indicadas."""
    env = {**os.environ, **env_extra}
    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(PORT),
            "--log-level",
            "warning",
        ],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )


def wait_ready(timeout: float = 45.0, proceso: subprocess.Popen | None = None) -> bool:
    """Espera a que el servidor responda."""
    inicio = time.monotonic()
    while time.monotonic() - inicio < timeout:
        if proceso is not None and proceso.poll() is not None:
            salida = proceso.stdout.read().decode("utf-8", errors="replace") if proceso.stdout else ""
            print(f"  el servidor termino con codigo {proceso.returncode}:")
            print("  " + salida[-800:].replace("\n", "\n  "))
            return False
        try:
            with urllib.request.urlopen(f"{BASE}/api/health", timeout=5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(1)
    return False


def main() -> int:
    global PORT, BASE
    fallos: list[str] = []

    print("[1] Con ENABLE_AGENT_PREVIEW=false")
    # Se fuerza el valor por entorno: en pydantic-settings las variables de
    # entorno tienen prioridad sobre el archivo .env, y este .env local
    # tiene la bandera activada para el desarrollo.
    PORT = find_free_port()
    BASE = f"http://127.0.0.1:{PORT}"
    proceso = start_server({"ENABLE_AGENT_PREVIEW": "false"})
    try:
        if not wait_ready(proceso=proceso):
            print("  FALLO el servidor no arranco")
            return 1
        codigo = call_preview()
        ok = codigo == 404
        print(f"  {'OK  ' if ok else 'FALLO'} /api/agent-preview -> {codigo} (se espera 404)")
        if not ok:
            fallos.append("el endpoint deberia estar oculto por defecto")
    finally:
        proceso.terminate()
        proceso.wait(timeout=15)

    print("\n[2] Con ENABLE_AGENT_PREVIEW=true")
    PORT = find_free_port()
    BASE = f"http://127.0.0.1:{PORT}"
    proceso = start_server({"ENABLE_AGENT_PREVIEW": "true"})
    try:
        if not wait_ready(proceso=proceso):
            print("  FALLO el servidor no arranco")
            return 1
        codigo = call_preview()
        ok = codigo == 200
        print(f"  {'OK  ' if ok else 'FALLO'} /api/agent-preview -> {codigo} (se espera 200)")
        if not ok:
            fallos.append("el endpoint deberia funcionar con la bandera activa")
    finally:
        proceso.terminate()
        proceso.wait(timeout=15)

    print("\n" + "=" * 60)
    if fallos:
        print("RESULTADO: fallos:")
        for f in fallos:
            print(f"  - {f}")
        return 1
    print("RESULTADO: la vista previa del agente esta protegida correctamente")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
