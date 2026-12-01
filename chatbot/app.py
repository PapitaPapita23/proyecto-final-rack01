"""Chatbot de atencion. Uso: python -m streamlit run chatbot/app.py"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import httpx
import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from ia.cadena import VARIANTES, procesar  # noqa: E402
from ia.cliente import ErrorIA, transcribir  # noqa: E402

URL = os.getenv("URL_SERVICIO", "http://127.0.0.1:8000")
REGISTRO = RAIZ / "evidencias" / "chatbot_interacciones.jsonl"


def api(metodo: str, ruta: str, datos: dict | None = None):
    r = httpx.request(metodo, f"{URL}{ruta}", json=datos, timeout=10)
    if r.is_error:
        st.error(f"El servicio respondió {r.status_code}: {r.text}")
        st.stop()
    return r.json()


def anotar(tipo: str, **datos) -> None:
    fila = {"fecha_hora": datetime.now().astimezone().isoformat(timespec="seconds"),
            "tipo": tipo, **datos}
    with REGISTRO.open("a", encoding="utf-8") as f:
        f.write(json.dumps(fila, ensure_ascii=False) + "\n")


st.set_page_config(page_title="Asistente de incidentes")
st.title("Asistente de incidentes")
try:
    incidentes = api("GET", "/api/incidentes")
except httpx.HTTPError:
    st.error("No hay conexión con el servicio. Inícielo y recargue la página.")
    st.stop()
if not incidentes:
    st.info("Todavía no hay incidentes. Publique una lectura mayor que 30 °C.")
    st.stop()

por_id = {i["incidente_id"]: i for i in incidentes}
elegido = st.sidebar.selectbox("Incidente", list(por_id))
variante = st.sidebar.radio("Prompt", VARIANTES, index=VARIANTES.index("zero_shot"))
inc = por_id[elegido]
st.write(f"**{elegido}** · {inc['equipo_id']} · {inc['temperatura_c']} °C · estado **{inc['estado']}**")
if inc["ficha"]:
    st.write(f"Ficha del bot: {inc['ficha']['ubicacion']} / {inc['ficha']['cola_atencion']}")

# Los mensajes y la propuesta se guardan por incidente para no mezclarlos.
mensajes = st.session_state.setdefault(f"mensajes_{elegido}", [])
clave_resultado = f"resultado_{elegido}"
nota = None

if inc["estado"] == "ABIERTO":
    st.info("Falta la ficha. Ejecute el bot RPA para este incidente.")
elif inc["estado"] == "CON_FICHA":
    grabado = st.audio_input("Grabe una nota de voz", key=f"grabado_{elegido}")
    subido = st.file_uploader("o suba un audio", type=["wav", "mp3", "m4a"], key=f"subido_{elegido}")
    audio = grabado or subido
    if audio and st.button("Transcribir y procesar"):
        try:
            nota = transcribir(audio.name, audio.getvalue())
            anotar("transcripcion", incidente_id=elegido, texto=nota)
        except ErrorIA as e:
            st.error(str(e))

for rol, texto in mensajes:
    st.chat_message(rol).write(texto)

# La nota escrita y la transcripcion siguen exactamente el mismo flujo.
nota = st.chat_input("Escriba la nota del incidente", disabled=inc["estado"] != "CON_FICHA") or nota
if nota:
    mensajes.append(("user", nota))
    try:
        with st.spinner("Preparando la propuesta"):
            resultado = procesar(nota, inc, variante)
        st.session_state[clave_resultado] = resultado
        anotar("propuesta", incidente_id=elegido, variante=variante, nota=nota, resultado=resultado)
        respuesta = (f"{resultado['propuesta']['resumen']} Prioridad "
                     f"{resultado['clasificacion']['prioridad']}. Acción sugerida: "
                     f"{resultado['accion_sugerida']}")
    except ErrorIA as e:
        st.session_state.pop(clave_resultado, None)
        anotar("error", incidente_id=elegido, variante=variante, nota=nota, detalle=str(e))
        respuesta = f"No se preparó la propuesta: {e}"
    mensajes.append(("assistant", respuesta))
    st.rerun()

resultado = st.session_state.get(clave_resultado)
if inc["estado"] == "CON_FICHA" and resultado:
    st.subheader("JSON validado")
    st.json(resultado["propuesta"])
    if st.button("Enviar propuesta para aprobación"):
        api("POST", f"/api/incidentes/{elegido}/propuesta", resultado["propuesta"])
        st.rerun()
elif inc["propuesta"]:
    st.subheader("Propuesta registrada")
    st.json(inc["propuesta"])

if inc["estado"] == "PROPUESTO":
    st.info("Pendiente de aprobación. Puede decidir aquí o en el formulario de n8n.")
    with st.form("decision"):
        aprobador = st.text_input("Nombre del encargado")
        decision = st.radio("Decisión", ["aprobar", "rechazar"], index=None)
        if st.form_submit_button("Registrar decisión"):
            if not aprobador.strip() or decision is None:
                st.error("Complete el nombre y la decisión.")
            else:
                api("POST", f"/api/incidentes/{elegido}/decision",
                    {"aprobador": aprobador, "decision": decision})
                st.rerun()
elif inc["estado"] == "APROBADO":
    if st.button("Crear ticket de prueba"):
        api("POST", f"/api/incidentes/{elegido}/ticket")
        st.rerun()
elif inc["ticket"]:
    st.success(f"Ticket {inc['ticket']['ticket_id']} creado.")
