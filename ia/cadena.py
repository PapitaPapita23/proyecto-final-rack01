"""Cadena de prompts: extraccion y resumen -> clasificacion -> accion sugerida."""
import json
import re
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from ia.cliente import ErrorIA, completar_json
from servicio.modelos import Estricto, Propuesta, Texto

PROMPTS = Path(__file__).resolve().parent / "prompts"
VARIANTES = ("zero_shot", "few_shot")


class Clasificacion(Estricto):
    prioridad: Literal["media", "alta"]
    motivo: Texto


class Accion(Estricto):
    accion_sugerida: Texto


def prompt(nombre: str) -> str:
    return (PROMPTS / f"{nombre}.md").read_text(encoding="utf-8")


def bloque(etiqueta: str, valor) -> str:
    texto = valor if isinstance(valor, str) else json.dumps(valor, ensure_ascii=False)
    # Escapar < impide que una nota cierre su etiqueta y se haga pasar por instruccion.
    return f"<{etiqueta}>{texto.replace('<', '&lt;')}</{etiqueta}>"


def validar(modelo, datos: dict):
    try:
        return modelo.model_validate(datos)
    except ValidationError as e:
        campos = ", ".join(".".join(map(str, d["loc"])) or "objeto" for d in e.errors())
        raise ErrorIA(f"La respuesta no cumple el esquema ({campos})") from e


def verificar(datos: dict, incidente: dict) -> Propuesta:
    """Comprueba el esquema y compara cada dato con la lectura y la ficha reales."""
    p = validar(Propuesta, datos)
    esperado = {"equipo_id": incidente["equipo_id"], "temperatura_c": incidente["temperatura_c"],
                "cola_atencion": incidente["ficha"]["cola_atencion"]}
    distintos = [c for c, v in esperado.items() if getattr(p, c) != v]
    if distintos:
        raise ErrorIA(f"Campos que no coinciden con la fuente: {', '.join(distintos)}")
    return p


def extraer(nota: str, incidente: dict, variante: str) -> dict:
    """Devuelve la respuesta original del modelo, todavia sin validar."""
    if variante not in VARIANTES:
        raise ValueError(f"Variante desconocida: {variante}")
    lectura = {c: incidente[c] for c in ("equipo_id", "temperatura_c")}
    entrada = "\n".join([bloque("nota", nota), bloque("lectura", lectura),
                         bloque("ficha", incidente["ficha"])])
    return completar_json(prompt(f"extraccion_{variante}_v1"), entrada)


def comprobar_texto(texto: str, incidente: dict, origen: str = "La nota") -> None:
    """Rechaza un texto con otro rack, otra temperatura o un codigo desconocido (RAG-01).

    Se usa con la nota y con el resumen de la IA. No depende del modelo.

    Solo reconoce cifras ('RACK-01', 'rack 1', '31,2 grados'), no numeros en palabras.
    """
    racks = {int(n) for n in re.findall(r"\brack[\s-]*(\d+)", texto, re.IGNORECASE)}
    if racks - {int(incidente["equipo_id"].removeprefix("RACK-"))}:
        raise ErrorIA(f"{origen} menciona otro equipo; el incidente es de {incidente['equipo_id']}")
    codigos = {c.upper() for c in re.findall(r"\b[A-Za-z]+-\d+\b", texto)}
    conocidos = {incidente["equipo_id"], incidente["ficha"]["ubicacion"].upper()}
    desconocidos = sorted(c for c in codigos - conocidos if not c.startswith("RACK-"))
    if desconocidos:
        raise ErrorIA(f"{origen} menciona un código desconocido: {', '.join(desconocidos)}")
    grados = re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:°|grados)", texto, re.IGNORECASE)
    if any(float(g.replace(",", ".")) != incidente["temperatura_c"] for g in grados):
        raise ErrorIA(f"{origen} menciona otra temperatura; la lectura es {incidente['temperatura_c']} °C")


def procesar(nota: str, incidente: dict, variante: str = "zero_shot") -> dict:
    if not incidente.get("ficha"):
        raise ErrorIA("El incidente no tiene ficha: primero debe ejecutarse el bot RPA")
    comprobar_texto(nota, incidente)
    propuesta = verificar(extraer(nota, incidente, variante), incidente).model_dump(by_alias=True)
    comprobar_texto(propuesta["resumen"], incidente, "El resumen de la IA")
    clasificacion = validar(Clasificacion, completar_json(
        prompt("clasificacion_v1"), bloque("incidente", propuesta))).model_dump()
    accion = validar(Accion, completar_json(
        prompt("accion_v1"),
        bloque("incidente", propuesta) + "\n" + bloque("clasificacion", clasificacion))).model_dump()
    return {"propuesta": propuesta, "clasificacion": clasificacion, **accion}
