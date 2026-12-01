"""Hace un caso automatizado completo y espera la decision de una persona en n8n.

Publica la lectura, ejecuta el bot, transcribe el audio, prepara y envia la propuesta de la IA
y abre el formulario. NO aprueba nada: alguien del equipo debe decidir en el navegador.
Si se crea el ticket, guarda el tiempo del KPI, que incluye la espera de la decision.

python scripts/caso_automatizado.py                  (usa la nota de voz sintetica)
python scripts/caso_automatizado.py --audio mi.wav   (usa una nota grabada por el equipo)
"""
import argparse
import subprocess  # nosec B404
import sys
import time
import webbrowser
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from ia.cadena import procesar  # noqa: E402
from ia.cliente import ErrorIA, transcribir  # noqa: E402
from iot.simulador import URL, publicar  # noqa: E402
from rpa.bot import ejecutar  # noqa: E402

FORMULARIO = "http://localhost:5678/form/ticket-rack"
ESPERA_MAXIMA_S = 900


def consultar(incidente_id: str) -> dict:
    r = httpx.get(f"{URL}/api/incidentes/{incidente_id}", timeout=10)
    r.raise_for_status()
    return r.json()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--audio", type=Path, default=RAIZ / "evidencias" / "audio" / "nota_voz_sintetica.wav")
    p.add_argument("--sin-navegador", action="store_true",
                   help="prepara la propuesta y termina sin abrir n8n ni medir (para probar el script)")
    a = p.parse_args()
    if not a.audio.is_file():
        sys.exit(f"No se encontró el audio: {a.audio}")

    # Se revisa todo antes de publicar la lectura, que es cuando empieza a correr el tiempo.
    try:
        httpx.get(f"{URL}/salud", timeout=5).raise_for_status()
        httpx.get(FORMULARIO, timeout=10).raise_for_status()
    except httpx.HTTPError as e:
        sys.exit(f"El servicio o n8n no responde. Inicie los contenedores. ({e})")

    incidente_id = publicar("RACK-01", 31.2)["incidente_id"]
    print(f"1. Alerta detectada: {incidente_id}")
    ficha = ejecutar(None, incidente_id)
    if ficha["estado"] != "OK":
        sys.exit(f"El bot derivó el caso a revisión: {ficha['motivo']}")
    print(f"2. Ficha del bot: {ficha['ubicacion']} / {ficha['cola_atencion']}")
    try:
        nota = transcribir(a.audio.name, a.audio.read_bytes())
        print(f"3. Transcripción: {nota}")
        propuesta = procesar(nota, consultar(incidente_id))["propuesta"]
    except ErrorIA as e:
        sys.exit(f"La IA no preparó una propuesta válida. El caso no se mide: {e}")
    httpx.post(f"{URL}/api/incidentes/{incidente_id}/propuesta", json=propuesta,
               timeout=10).raise_for_status()
    print(f"4. Propuesta enviada: {propuesta['resumen']}")
    if a.sin_navegador:
        print("Prueba terminada. No se abrió n8n ni se guardó una medición.")
        return

    webbrowser.open(f"{FORMULARIO}?incidente_id={incidente_id}")
    print(f"5. En el navegador, envíe {incidente_id}, revise los datos y decida. Esperando...")
    limite = time.monotonic() + ESPERA_MAXIMA_S
    while time.monotonic() < limite:
        estado = consultar(incidente_id)["estado"]
        if estado == "TICKET_CREADO":
            print("6. Ticket creado después de la aprobación.")
            sys.exit(subprocess.run([sys.executable, str(RAIZ / "kpi" / "medir.py"), "auto",  # nosec B603
                                     "--incidente", incidente_id]).returncode)
        if estado in ("RECHAZADO", "EN_REVISION"):
            sys.exit(f"El caso terminó en {estado}. No se guardó una medición.")
        time.sleep(1)
    sys.exit(f"Nadie decidió a tiempo. {incidente_id} no se midió.")


if __name__ == "__main__":
    main()
