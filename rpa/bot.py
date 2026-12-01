"""Bot RPA: usa la interfaz web del catalogo como lo haria una persona.

Busca el equipo, lee la ficha en pantalla, la exporta a JSON y CSV y la asocia al incidente.
Si no hay ficha o esta incompleta, registra la excepcion y deriva el caso a revision.

python -m rpa.bot --incidente INC-001   (agregue --visible para ver el navegador)
python -m rpa.bot --equipo RACK-03      (consulta suelta, sin incidente)
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import httpx
from playwright.sync_api import Error as ErrorNavegador
from playwright.sync_api import sync_playwright

URL = os.getenv("URL_SERVICIO", "http://127.0.0.1:8000")
SALIDAS = Path(os.getenv("RPA_SALIDAS", Path(__file__).resolve().parent / "salidas"))
CAMPOS = ("equipo_id", "ubicacion", "cola_atencion")


class FichaInvalida(Exception):
    """El catalogo no tiene una ficha utilizable para el equipo pedido."""


def consultar(equipo_id: str, visible: bool = False, captura: Path | None = None) -> dict:
    with sync_playwright() as pw:
        # Usa el Chrome o Edge instalado: no hace falta descargar otro navegador.
        navegador = pw.chromium.launch(channel=os.getenv("RPA_NAVEGADOR", "chrome"),
                                       headless=not visible, slow_mo=600 if visible else 0)
        try:
            pagina = navegador.new_page(viewport={"width": 900, "height": 600})
            pagina.goto(f"{URL}/catalogo")
            pagina.fill("#equipo", equipo_id)
            pagina.click("#buscar")
            pagina.wait_for_selector("#ficha, #sin-resultado", timeout=10_000)
            if captura:
                pagina.screenshot(path=captura)
            if pagina.locator("#sin-resultado").count():
                raise FichaInvalida(f"Equipo inexistente en el catálogo: {equipo_id}")
            ficha = {c: pagina.locator(f'[data-campo="{c}"]').inner_text().strip() for c in CAMPOS}
        finally:
            navegador.close()
    if ficha["equipo_id"] != equipo_id:
        raise FichaInvalida(f"El catálogo devolvió {ficha['equipo_id']} en lugar de {equipo_id}")
    faltan = [c for c in CAMPOS if not ficha[c]]
    if faltan:
        raise FichaInvalida(f"Ficha incompleta de {equipo_id}: falta {', '.join(faltan)}")
    return ficha


def exportar(resultado: dict) -> None:
    nombre = f"{resultado['incidente_id'] or 'consulta'}_{resultado['equipo_id']}"
    (SALIDAS / f"{nombre}.json").write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    with (SALIDAS / f"{nombre}.csv").open("w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.DictWriter(f, fieldnames=list(resultado))
        escritor.writeheader()
        escritor.writerow(resultado)
    with (SALIDAS / "bot.log").open("a", encoding="utf-8") as f:
        f.write(json.dumps(resultado, ensure_ascii=False) + "\n")


def enviar(ruta: str, datos: dict) -> None:
    r = httpx.post(f"{URL}{ruta}", json=datos, timeout=10)
    if r.is_error:
        raise RuntimeError(f"El servicio rechazó los datos ({r.status_code}): {r.text}")


def ejecutar(equipo_id: str | None, incidente_id: str | None, visible: bool = False) -> dict:
    SALIDAS.mkdir(parents=True, exist_ok=True)
    if incidente_id:
        r = httpx.get(f"{URL}/api/incidentes/{incidente_id}", timeout=10)
        r.raise_for_status()
        # El equipo sale del incidente: asi no se puede consultar otro por error.
        equipo_id = r.json()["equipo_id"]
    resultado = {"fecha_hora": datetime.now().astimezone().isoformat(timespec="seconds"),
                 "incidente_id": incidente_id, "equipo_id": equipo_id,
                 "ubicacion": None, "cola_atencion": None, "estado": "OK", "motivo": None}
    captura = SALIDAS / f"{incidente_id or 'consulta'}_{equipo_id}.png"
    ficha = None
    try:
        ficha = consultar(equipo_id, visible, captura)
        resultado |= ficha
    except FichaInvalida as e:
        resultado |= {"estado": "EXCEPCION", "motivo": str(e)}
    except ErrorNavegador as e:
        detalle = str(e).splitlines()[0][:400]
        resultado |= {"estado": "EXCEPCION", "motivo": f"Falló la consulta web: {detalle}"}
    exportar(resultado)
    if ficha is None:
        enviar("/api/excepciones", {"incidente_id": incidente_id, "equipo_id": equipo_id,
                                    "origen": "rpa", "motivo": resultado["motivo"]})
    elif incidente_id:
        enviar(f"/api/incidentes/{incidente_id}/ficha", ficha)
    return resultado


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    grupo = p.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--incidente")
    grupo.add_argument("--equipo")
    p.add_argument("--visible", action="store_true", help="muestra el navegador durante la demo")
    a = p.parse_args()
    salida = ejecutar(a.equipo, a.incidente, a.visible)
    print(json.dumps(salida, ensure_ascii=False, indent=2))
    sys.exit(0 if salida["estado"] == "OK" else 2)
