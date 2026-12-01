"""Llamadas a una API compatible con OpenAI. La clave se lee de .env y no se registra."""
import json
import os
from pathlib import Path

import httpx


def cargar_env(ruta: Path = Path(__file__).resolve().parent.parent / ".env") -> None:
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        if "=" in linea and not linea.lstrip().startswith("#"):
            clave, valor = linea.split("=", 1)
            os.environ.setdefault(clave.strip(), valor.strip())


cargar_env()


class ErrorIA(Exception):
    """La API no esta configurada, fallo o devolvio algo que no se puede usar."""


def _config(nombre: str) -> str:
    valor = os.getenv(nombre, "")
    if not valor or valor.startswith("REEMPLAZAR"):
        raise ErrorIA(f"Falta configurar {nombre} en el archivo .env")
    return valor


def _post(ruta: str, base: str | None = None, **datos) -> dict:
    url = (base or _config("IA_URL_BASE")).rstrip("/") + ruta
    try:
        r = httpx.post(url, headers={"Authorization": f"Bearer {_config('IA_API_KEY')}"},
                       timeout=60, **datos)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        raise ErrorIA(f"La API respondió {e.response.status_code}: {e.response.text[:300]}") from e
    except (httpx.HTTPError, ValueError) as e:
        raise ErrorIA(f"No se pudo usar la API: {e}") from e


def completar_json(instrucciones: str, entrada: str) -> dict:
    r = _post("/chat/completions", json={
        "model": _config("IA_MODELO_CHAT"), "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": instrucciones},
                     {"role": "user", "content": entrada}]})
    try:
        datos = json.loads(r["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise ErrorIA("El modelo no devolvió un JSON válido") from e
    if not isinstance(datos, dict):
        raise ErrorIA("El modelo devolvió JSON, pero no un objeto")
    return datos


# Da contexto sobre las palabras del caso, sin incluir el numero del rack ni la temperatura.
VOCABULARIO = "Nota de voz sobre un rack del laboratorio. Los equipos se llaman rack y un número. Temperatura en grados."


def transcribir(nombre: str, contenido: bytes) -> str:
    # IA_URL_AUDIO solo hace falta si el audio usa otro servidor (como en la IA local).
    r = _post("/audio/transcriptions", os.getenv("IA_URL_AUDIO"), files={"file": (nombre, contenido)},
              data={"model": _config("IA_MODELO_AUDIO"), "language": "es", "prompt": VOCABULARIO})
    texto = str(r.get("text", "")).strip()
    if not texto:
        raise ErrorIA("La transcripción llegó vacía")
    return texto
