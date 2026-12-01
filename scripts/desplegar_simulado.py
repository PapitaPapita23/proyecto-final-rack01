"""Tarea repetible: inicia la imagen ya construida y comprueba alli la regla de alerta.

Usa un contenedor temporal en el puerto 8010 y lo borra al terminar.
Uso: python scripts/desplegar_simulado.py [imagen]
"""
import http.client
import json
import subprocess  # nosec B404
import sys
import time

IMAGEN = sys.argv[1] if len(sys.argv) > 1 else "rack01-servicio:local"
NOMBRE, PUERTO = "rack01-simulado", 8010


def docker(*argumentos: str, comprobar: bool = True) -> None:
    subprocess.run(["docker", *argumentos], check=comprobar,  # nosec B603 B607
                   stdout=subprocess.DEVNULL, stderr=None if comprobar else subprocess.DEVNULL)


def pedir(metodo: str, ruta: str, datos: dict | None = None) -> dict:
    con = http.client.HTTPConnection("127.0.0.1", PUERTO, timeout=5)
    try:
        con.request(metodo, ruta, json.dumps(datos) if datos else None,
                    {"Content-Type": "application/json"})
        r = con.getresponse()
        cuerpo = r.read().decode()
    finally:
        con.close()
    if r.status >= 400:
        sys.exit(f"{metodo} {ruta} respondió {r.status}: {cuerpo}")
    return json.loads(cuerpo)


def esperar() -> dict:
    for _ in range(30):
        try:
            return pedir("GET", "/salud")
        except (OSError, http.client.HTTPException):
            time.sleep(1)
    sys.exit("El servicio no respondió a tiempo.")


def probar(lectura_id: str, temperatura: float, incidente_esperado: str | None) -> None:
    r = pedir("POST", "/api/lecturas", {
        "lectura_id": lectura_id, "equipo_id": "RACK-01", "temperatura_c": temperatura,
        "fecha_hora": "2026-12-01T10:00:00-05:00"})
    print(f"{temperatura} grados: {json.dumps(r)}")
    if r["incidente_id"] != incidente_esperado:
        sys.exit(f"Se esperaba incidente_id={incidente_esperado}")


docker("rm", "-f", NOMBRE, comprobar=False)
try:
    docker("run", "-d", "--name", NOMBRE, "-p", f"127.0.0.1:{PUERTO}:8000", IMAGEN)
    print(json.dumps(esperar()))
    probar("DEP-1", 30.0, None)
    probar("DEP-2", 31.2, "INC-001")
    print(f"Despliegue simulado correcto: {IMAGEN}")
finally:
    docker("rm", "-f", NOMBRE, comprobar=False)
