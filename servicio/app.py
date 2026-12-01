"""Servicio central: recibe lecturas, abre incidentes y registra tickets aprobados."""
import html
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from servicio.modelos import Decision, Excepcion, Ficha, Lectura, Propuesta
from servicio.reglas import UMBRAL_C, es_alerta

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLAS = Path(__file__).resolve().parent / "plantillas"
ZONA = ZoneInfo(os.getenv("ZONA_HORARIA", "America/Lima"))
CERRADOS = {"TICKET_CREADO", "RECHAZADO"}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS lecturas (
  lectura_id TEXT PRIMARY KEY, equipo_id TEXT NOT NULL, temperatura_c REAL NOT NULL,
  fecha_hora TEXT NOT NULL, recibida_en TEXT NOT NULL, alerta INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS incidentes (
  num INTEGER PRIMARY KEY AUTOINCREMENT,
  lectura_id TEXT NOT NULL UNIQUE REFERENCES lecturas(lectura_id),
  equipo_id TEXT NOT NULL, temperatura_c REAL NOT NULL, detectado_en TEXT NOT NULL,
  estado TEXT NOT NULL, ficha TEXT, propuesta TEXT);
CREATE TABLE IF NOT EXISTS tickets (
  num INTEGER PRIMARY KEY AUTOINCREMENT,
  incidente_num INTEGER NOT NULL UNIQUE REFERENCES incidentes(num),
  contenido TEXT NOT NULL, creado_en TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS eventos (
  num INTEGER PRIMARY KEY AUTOINCREMENT, fecha_hora TEXT NOT NULL, incidente_id TEXT,
  equipo_id TEXT, tipo TEXT NOT NULL, detalle TEXT NOT NULL);
"""

app = FastAPI(title="Monitoreo de RACK-01")


def ahora() -> str:
    return datetime.now(ZONA).isoformat(timespec="milliseconds")


@contextmanager
def bd():
    """Abre la base, confirma al terminar y revierte todo si algo falla."""
    ruta = Path(os.getenv("RUTA_BD", str(RAIZ / "datos" / "rack01.db")))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        con.executescript(ESQUEMA)
        # Toma el bloqueo desde el inicio: dos pedidos simultaneos no duplican tickets.
        con.execute("BEGIN IMMEDIATE")
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


def evento(con, tipo: str, detalle: str, incidente_id=None, equipo_id=None) -> None:
    con.execute(
        "INSERT INTO eventos (fecha_hora, incidente_id, equipo_id, tipo, detalle) VALUES (?,?,?,?,?)",
        (ahora(), incidente_id, equipo_id, tipo, detalle))


def codigo(prefijo: str, num: int) -> str:
    return f"{prefijo}-{num:03d}"


def buscar(con, incidente_id: str):
    numero = incidente_id.removeprefix("INC-")
    fila = None
    if numero.isascii() and numero.isdigit() and len(numero) < 10:
        fila = con.execute("SELECT * FROM incidentes WHERE num = ?", (int(numero),)).fetchone()
    if fila is None or codigo("INC", fila["num"]) != incidente_id:
        raise HTTPException(404, f"No existe el incidente {incidente_id}")
    return fila


def exigir(fila, *estados: str) -> None:
    if fila["estado"] not in estados:
        raise HTTPException(409, f"El estado es {fila['estado']} y se esperaba {' o '.join(estados)}")


def vista(con, fila) -> dict:
    ticket = con.execute("SELECT * FROM tickets WHERE incidente_num = ?", (fila["num"],)).fetchone()
    return {
        "incidente_id": codigo("INC", fila["num"]),
        "lectura_id": fila["lectura_id"],
        "equipo_id": fila["equipo_id"],
        "temperatura_c": fila["temperatura_c"],
        "detectado_en": fila["detectado_en"],
        "estado": fila["estado"],
        "ficha": json.loads(fila["ficha"]) if fila["ficha"] else None,
        "propuesta": json.loads(fila["propuesta"]) if fila["propuesta"] else None,
        "ticket": ({"ticket_id": codigo("TCK", ticket["num"]), "creado_en": ticket["creado_en"],
                    **json.loads(ticket["contenido"])} if ticket else None),
    }


@app.get("/salud")
def salud():
    return {"estado": "ok", "umbral_c": UMBRAL_C, "zona_horaria": ZONA.key}


# ---------- IoT ----------
@app.post("/api/lecturas", status_code=201)
def recibir_lectura(lectura: Lectura):
    fecha = lectura.fecha_hora.astimezone(ZONA).isoformat()
    with bd() as con:
        previa = con.execute("SELECT * FROM lecturas WHERE lectura_id = ?",
                             (lectura.lectura_id,)).fetchone()
        if previa:
            # Un reintento del sensor no debe abrir otro incidente.
            if (previa["equipo_id"], previa["temperatura_c"], previa["fecha_hora"]) != (
                    lectura.equipo_id, lectura.temperatura_c, fecha):
                raise HTTPException(409, "Ese lectura_id ya existe con otros datos")
            inc = con.execute("SELECT num FROM incidentes WHERE lectura_id = ?",
                              (lectura.lectura_id,)).fetchone()
            return {"lectura_id": lectura.lectura_id, "alerta": bool(previa["alerta"]),
                    "incidente_id": codigo("INC", inc["num"]) if inc else None, "duplicada": True}

        alerta = es_alerta(lectura.temperatura_c)
        momento = ahora()
        con.execute("INSERT INTO lecturas VALUES (?,?,?,?,?,?)",
                    (lectura.lectura_id, lectura.equipo_id, lectura.temperatura_c,
                     fecha, momento, int(alerta)))
        incidente_id = None
        if alerta:
            cur = con.execute(
                "INSERT INTO incidentes (lectura_id, equipo_id, temperatura_c, detectado_en, estado) "
                "VALUES (?,?,?,?,'ABIERTO')",
                (lectura.lectura_id, lectura.equipo_id, lectura.temperatura_c, momento))
            incidente_id = codigo("INC", cur.lastrowid)
            evento(con, "INCIDENTE_ABIERTO",
                   f"{lectura.lectura_id}: {lectura.temperatura_c} °C supera {UMBRAL_C} °C",
                   incidente_id, lectura.equipo_id)
        return {"lectura_id": lectura.lectura_id, "alerta": alerta,
                "incidente_id": incidente_id, "duplicada": False}


@app.get("/api/lecturas")
def listar_lecturas(equipo_id: str | None = None):
    with bd() as con:
        filas = con.execute(
            "SELECT l.*, i.num AS inc FROM lecturas l LEFT JOIN incidentes i "
            "ON i.lectura_id = l.lectura_id WHERE ?1 IS NULL OR l.equipo_id = ?1 "
            "ORDER BY l.rowid DESC LIMIT 200", (equipo_id,)).fetchall()
    return [{"lectura_id": f["lectura_id"], "equipo_id": f["equipo_id"],
             "temperatura_c": f["temperatura_c"], "fecha_hora": f["fecha_hora"],
             "recibida_en": f["recibida_en"], "alerta": bool(f["alerta"]),
             "incidente_id": codigo("INC", f["inc"]) if f["inc"] else None} for f in filas]


# ---------- Incidentes ----------
@app.get("/api/incidentes")
def listar_incidentes():
    with bd() as con:
        return [vista(con, f) for f in
                con.execute("SELECT * FROM incidentes ORDER BY num DESC").fetchall()]


@app.get("/api/incidentes/{incidente_id}")
def ver_incidente(incidente_id: str):
    with bd() as con:
        return vista(con, buscar(con, incidente_id))


@app.post("/api/incidentes/{incidente_id}/ficha")
def guardar_ficha(incidente_id: str, ficha: Ficha):
    """La llama el bot RPA. Rechaza la ficha de cualquier otro equipo."""
    with bd() as con:
        fila = buscar(con, incidente_id)
        exigir(fila, "ABIERTO")
        if ficha.equipo_id != fila["equipo_id"]:
            raise HTTPException(
                409, f"La ficha es de {ficha.equipo_id} y el incidente es de {fila['equipo_id']}")
        con.execute("UPDATE incidentes SET ficha = ?, estado = 'CON_FICHA' WHERE num = ?",
                    (ficha.model_dump_json(), fila["num"]))
        evento(con, "FICHA_RPA", f"{ficha.ubicacion} / {ficha.cola_atencion}",
               incidente_id, ficha.equipo_id)
        return vista(con, buscar(con, incidente_id))


@app.post("/api/incidentes/{incidente_id}/propuesta")
def guardar_propuesta(incidente_id: str, propuesta: Propuesta):
    """Recibe el JSON de la IA y lo compara con la lectura y la ficha reales."""
    with bd() as con:
        fila = buscar(con, incidente_id)
        exigir(fila, "CON_FICHA")
        esperado = {"equipo_id": fila["equipo_id"], "temperatura_c": fila["temperatura_c"],
                    "cola_atencion": json.loads(fila["ficha"])["cola_atencion"]}
        distintos = [c for c, valor in esperado.items() if getattr(propuesta, c) != valor]
        if distintos:
            raise HTTPException(
                422, f"La propuesta no coincide con la lectura o la ficha: {', '.join(distintos)}")
        con.execute("UPDATE incidentes SET propuesta = ?, estado = 'PROPUESTO' WHERE num = ?",
                    (propuesta.model_dump_json(by_alias=True), fila["num"]))
        evento(con, "PROPUESTA_IA", propuesta.resumen, incidente_id, fila["equipo_id"])
        return vista(con, buscar(con, incidente_id))


@app.post("/api/incidentes/{incidente_id}/decision")
def decidir(incidente_id: str, decision: Decision):
    """Registra la decision del encargado. Es el paso previo obligatorio al ticket."""
    with bd() as con:
        fila = buscar(con, incidente_id)
        exigir(fila, "PROPUESTO")
        estado = "APROBADO" if decision.decision == "aprobar" else "RECHAZADO"
        con.execute("UPDATE incidentes SET estado = ? WHERE num = ?", (estado, fila["num"]))
        evento(con, estado, f"Decisión de {decision.aprobador}", incidente_id, fila["equipo_id"])
        return vista(con, buscar(con, incidente_id))


@app.post("/api/incidentes/{incidente_id}/ticket")
def crear_ticket(incidente_id: str):
    """Funcion de productividad (Unidad 2) que tambien usa el agente (Unidad 4)."""
    with bd() as con:
        fila = buscar(con, incidente_id)
        if fila["estado"] == "TICKET_CREADO":
            return vista(con, fila)  # repetir la llamada no duplica el ticket
        exigir(fila, "APROBADO")
        contenido = {"incidente_id": incidente_id, "lectura_id": fila["lectura_id"],
                     **json.loads(fila["propuesta"]),
                     "ubicacion": json.loads(fila["ficha"])["ubicacion"]}
        cur = con.execute("INSERT INTO tickets (incidente_num, contenido, creado_en) VALUES (?,?,?)",
                          (fila["num"], json.dumps(contenido, ensure_ascii=False), ahora()))
        con.execute("UPDATE incidentes SET estado = 'TICKET_CREADO' WHERE num = ?", (fila["num"],))
        evento(con, "TICKET_CREADO", codigo("TCK", cur.lastrowid), incidente_id, fila["equipo_id"])
        return vista(con, buscar(con, incidente_id))


@app.post("/api/excepciones", status_code=201)
def registrar_excepcion(exc: Excepcion):
    """Registra el problema y deriva el incidente, si existe, a revision humana."""
    with bd() as con:
        equipo_id, estado, fila = exc.equipo_id, None, None
        if exc.incidente_id:
            try:
                fila = buscar(con, exc.incidente_id)
            except HTTPException:
                fila = None  # un ID desconocido tambien debe quedar registrado
        if fila is not None:
            if fila["estado"] in CERRADOS:
                raise HTTPException(409, f"El incidente ya está cerrado ({fila['estado']})")
            if equipo_id and equipo_id != fila["equipo_id"]:
                raise HTTPException(409, "El equipo de la excepción no coincide con el incidente")
            equipo_id, estado = fila["equipo_id"], "EN_REVISION"
            con.execute("UPDATE incidentes SET estado = 'EN_REVISION' WHERE num = ?", (fila["num"],))
        evento(con, "EXCEPCION", f"[{exc.origen}] {exc.motivo}", exc.incidente_id, equipo_id)
        return {"registrada": True, "incidente_id": exc.incidente_id, "estado": estado}


@app.get("/api/eventos")
def listar_eventos(incidente_id: str | None = None):
    with bd() as con:
        filas = con.execute(
            "SELECT * FROM eventos WHERE ?1 IS NULL OR incidente_id = ?1 ORDER BY num",
            (incidente_id,)).fetchall()
    return [dict(f) for f in filas]


# ---------- Interfaces web ----------
@app.get("/", response_class=HTMLResponse)
def tablero():
    return (PLANTILLAS / "tablero.html").read_text(encoding="utf-8")


@app.get("/catalogo", response_class=HTMLResponse)
def catalogo(equipo: str = ""):
    """Web de practica que consulta el bot. Solo acepta coincidencias exactas."""
    resultado = ""
    if equipo:
        fichas = json.loads((RAIZ / "datos" / "catalogo.json").read_text(encoding="utf-8"))
        ficha = next((f for f in fichas if f["equipo_id"] == equipo.strip()), None)
        if ficha:
            filas = "".join(
                f'<dt>{nombre}</dt><dd data-campo="{campo}">{html.escape(ficha[campo])}</dd>'
                for nombre, campo in (("Equipo", "equipo_id"), ("Ubicación", "ubicacion"),
                                      ("Cola de atención", "cola_atencion")))
            resultado = f'<dl id="ficha">{filas}</dl>'
        else:
            resultado = f'<p id="sin-resultado">No hay ficha para {html.escape(equipo)}.</p>'
    plantilla = (PLANTILLAS / "catalogo.html").read_text(encoding="utf-8")
    return plantilla.replace("<!--RESULTADO-->", resultado)
