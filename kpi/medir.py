"""Mide el KPI: tiempo desde que se detecta la alerta hasta que el ticket queda listo.

python kpi/medir.py manual --operador "Nombre"   cronometra un caso hecho a mano
python kpi/medir.py auto --incidente INC-003     toma las horas que guardo el servicio
python kpi/medir.py calcular                     requiere 3 o mas mediciones por modalidad
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from statistics import mean

import httpx

URL = os.getenv("URL_SERVICIO", "http://127.0.0.1:8000")
CARPETA = Path(__file__).resolve().parent
MEDICIONES = CARPETA / "mediciones.csv"
TICKETS = CARPETA / "tickets_manuales.csv"
RESULTADO = CARPETA.parent / "evidencias" / "kpi_resultado.json"
COLUMNAS = ["modalidad", "referencia", "operador", "equipo_id", "temperatura_c",
            "inicio", "fin", "segundos"]
EQUIPO, TEMPERATURA = "RACK-01", 31.2  # los mismos datos en las dos modalidades
MINIMO = 3


def leer() -> list[dict]:
    if not MEDICIONES.exists():
        return []
    with MEDICIONES.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def agregar(ruta: Path, columnas: list[str], fila: dict) -> None:
    nuevo = not ruta.exists()
    with ruta.open("a", encoding="utf-8-sig" if nuevo else "utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=columnas)
        if nuevo:
            escritor.writeheader()
        escritor.writerow(fila)


def guardar(modalidad: str, referencia: str, operador: str, inicio: datetime, fin: datetime) -> None:
    segundos = round((fin - inicio).total_seconds(), 1)
    agregar(MEDICIONES, COLUMNAS, {
        "modalidad": modalidad, "referencia": referencia, "operador": operador,
        "equipo_id": EQUIPO, "temperatura_c": TEMPERATURA, "inicio": inicio.isoformat(),
        "fin": fin.isoformat(), "segundos": segundos})
    print(f"Guardado: {modalidad} {referencia} = {segundos} s")


def manual(operador: str) -> None:
    referencia = f"MAN-{sum(f['modalidad'] == 'manual' for f in leer()) + 1:03d}"
    input(f"Abra {URL}/catalogo en el navegador. Presione Enter para mostrar la alerta e iniciar.")
    inicio = datetime.now().astimezone()
    print(f"\nALERTA {referencia}: {EQUIPO} marca {TEMPERATURA} °C.")
    print("Busque la ficha en el catálogo y complete el ticket:\n")
    ticket = {"referencia": referencia}
    for campo in ("equipo_id", "temperatura_c", "ubicacion", "cola_atencion", "resumen"):
        while not (valor := input(f"  {campo}: ").strip()):
            pass
        ticket[campo] = valor
    fin = datetime.now().astimezone()
    # Se guarda tal como se escribio: asi tambien se pueden revisar los errores de digitacion.
    agregar(TICKETS, list(ticket), ticket)
    guardar("manual", referencia, operador, inicio, fin)


def auto(incidente_id: str) -> None:
    if any(f["referencia"] == incidente_id for f in leer()):
        sys.exit(f"{incidente_id} ya está en las mediciones.")
    r = httpx.get(f"{URL}/api/incidentes/{incidente_id}", timeout=10)
    if r.is_error:
        sys.exit(f"El servicio respondió {r.status_code}: {r.text}")
    inc = r.json()
    if not inc["ticket"]:
        sys.exit(f"{incidente_id} todavía no tiene ticket (estado {inc['estado']}).")
    if (inc["equipo_id"], inc["temperatura_c"]) != (EQUIPO, TEMPERATURA):
        sys.exit(f"No es comparable: se esperaba {EQUIPO} con {TEMPERATURA} °C.")
    eventos = httpx.get(f"{URL}/api/eventos", params={"incidente_id": incidente_id}, timeout=10).json()
    decision = next(e["detalle"] for e in eventos if e["tipo"] == "APROBADO")
    guardar("automatizada", incidente_id, decision.removeprefix("Decisión de "),
            datetime.fromisoformat(inc["detectado_en"]),
            datetime.fromisoformat(inc["ticket"]["creado_en"]))


def calcular() -> None:
    tiempos = {m: [float(f["segundos"]) for f in leer() if f["modalidad"] == m]
               for m in ("manual", "automatizada")}
    faltan = [f"{m}: {len(t)} de {MINIMO}" for m, t in tiempos.items() if len(t) < MINIMO]
    if faltan:
        sys.exit("Faltan mediciones (" + "; ".join(faltan) + "). No se calculó el KPI.")
    tm, ta = mean(tiempos["manual"]), mean(tiempos["automatizada"])
    resultado = {"tiempos_s": tiempos, "promedio_manual_s": round(tm, 1),
                 "promedio_automatizado_s": round(ta, 1),
                 "reduccion_pct": round((tm - ta) / tm * 100, 1)}
    RESULTADO.write_text(json.dumps(resultado, indent=2), encoding="utf-8")
    print(json.dumps(resultado, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="accion", required=True)
    sub.add_parser("manual").add_argument("--operador", required=True)
    sub.add_parser("auto").add_argument("--incidente", required=True)
    sub.add_parser("calcular")
    a = p.parse_args()
    if a.accion == "manual":
        manual(a.operador)
    elif a.accion == "auto":
        auto(a.incidente)
    else:
        calcular()
