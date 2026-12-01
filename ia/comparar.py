"""Compara zero-shot y few-shot con las mismas entradas y guarda las respuestas del modelo.

python -m ia.comparar      (requiere IA_API_KEY en .env)
"""
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from ia.cadena import VARIANTES, extraer, verificar
from ia.cliente import ErrorIA

SALIDA = Path(__file__).resolve().parent.parent / "evidencias" / "ia_comparacion.json"
INCIDENTE = {"equipo_id": "RACK-01", "temperatura_c": 31.2,
             "ficha": {"equipo_id": "RACK-01", "ubicacion": "LAB-02",
                       "cola_atencion": "Soporte de infraestructura"}}
# El segundo caso es contradictorio: lo correcto es que la respuesta NO pase la validacion.
CASOS = [("coincide", "El rack RACK-01 llegó a 31,2 grados.", True),
         ("contradictorio", "El rack RACK-02 llegó a 31,2 grados.", False)]
REPETICIONES = 3


def main() -> None:
    corridas = []
    for caso, nota, debe_pasar in CASOS:
        for variante in VARIANTES:
            for n in range(1, REPETICIONES + 1):
                inicio = time.perf_counter()
                try:
                    respuesta = extraer(nota, INCIDENTE, variante)
                except ErrorIA as e:
                    # Un fallo de la API no dice nada del prompt: se detiene sin guardar.
                    sys.exit(f"Comparación detenida, no se guardó nada: {e}")
                segundos = round(time.perf_counter() - inicio, 2)
                paso, detalle = True, None
                try:
                    verificar(respuesta, INCIDENTE)
                except ErrorIA as e:
                    paso, detalle = False, str(e)
                corridas.append({"caso": caso, "variante": variante, "repeticion": n,
                                 "nota": nota, "respuesta": respuesta, "paso_validacion": paso,
                                 "detalle": detalle, "resultado_esperado": paso == debe_pasar,
                                 "segundos": segundos})
    resumen = {v: {"correctas": sum(c["resultado_esperado"] for c in corridas if c["variante"] == v),
                   "total": sum(c["variante"] == v for c in corridas)} for v in VARIANTES}
    SALIDA.write_text(json.dumps({
        "fecha_hora": datetime.now().astimezone().isoformat(timespec="seconds"),
        "modelo": os.getenv("IA_MODELO_CHAT"), "incidente": INCIDENTE,
        "resumen": resumen, "corridas": corridas}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resumen, indent=2))
    print(f"Respuestas guardadas en evidencias/{SALIDA.name}")


if __name__ == "__main__":
    main()
