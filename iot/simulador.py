"""Sensor simulado: publica lecturas por HTTP con ID, equipo y hora.

python -m iot.simulador                                      (las cinco lecturas del caso)
python -m iot.simulador --temperatura 31.2 --equipo RACK-99  (una sola lectura)
"""
import argparse
import json
import os
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

URL = os.getenv("URL_SERVICIO", "http://127.0.0.1:8000")
ZONA = ZoneInfo(os.getenv("ZONA_HORARIA", "America/Lima"))
DATOS = Path(__file__).resolve().parent.parent / "datos" / "lecturas.json"


def publicar(equipo_id: str, temperatura_c: float) -> dict:
    momento = datetime.now(ZONA)
    lectura = {"lectura_id": f"LEC-{momento:%Y%m%d-%H%M%S-%f}", "equipo_id": equipo_id,
               "temperatura_c": temperatura_c,
               "fecha_hora": momento.isoformat(timespec="milliseconds")}
    r = httpx.post(f"{URL}/api/lecturas", json=lectura, timeout=10)
    r.raise_for_status()
    return lectura | r.json()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--equipo", default="RACK-01")
    p.add_argument("--temperatura", type=float)
    p.add_argument("--pausa", type=float, default=1, help="segundos entre lecturas")
    a = p.parse_args()
    valores = [a.temperatura] if a.temperatura is not None else json.loads(DATOS.read_text())
    for n, valor in enumerate(valores):
        if n:
            time.sleep(a.pausa)
        print(json.dumps(publicar(a.equipo, valor), ensure_ascii=False))
