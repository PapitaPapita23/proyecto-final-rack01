"""Prueba el prototipo completo en Google Chrome y guarda capturas y resultados.

Crea lecturas e incidentes NUEVOS en el servicio. No usa INC-001 ni mide el KPI.
El script registra las decisiones como "Prueba automatizada (script)":
NO son aprobaciones humanas.

python scripts/prueba_navegador.py            (con los contenedores encendidos)
python scripts/prueba_navegador.py --oculto   (sin mostrar Chrome)
"""
import argparse
import json
import os
import re
import shutil
import subprocess  # nosec B404
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from iot.simulador import URL, publicar  # noqa: E402

SALIDA = RAIZ / "evidencias" / "navegador"
AUDIO = RAIZ / "evidencias" / "audio" / "nota_voz_sintetica.wav"
FORMULARIO = "http://localhost:5678/form/ticket-rack"
PUERTO_CHATBOT = 8511  # distinto del 8501 para no interferir con la demostracion
CHATBOT = f"http://127.0.0.1:{PUERTO_CHATBOT}"
APROBADOR = "Prueba automatizada (script)"
INTENTOS_N8N = 3
MINIMO_LIBRE_GB = 1
AJENOS = ("INC-001", "INC-002", "INC-003", "INC-004", "INC-005")

resultados: list[dict] = []


def api(ruta: str):
    r = httpx.get(f"{URL}{ruta}", timeout=10)
    r.raise_for_status()
    return r.json()


def incidente(incidente_id: str) -> dict:
    return api(f"/api/incidentes/{incidente_id}")


def comprobar(condicion: bool, detalle: str) -> None:
    if not condicion:
        raise RuntimeError(detalle)


def caso(codigo: str, nombre: str, esperado: str, funcion):
    """Ejecuta un caso y guarda el resultado, tambien si falla."""
    libre = shutil.disk_usage(RAIZ).free / 1024**3
    if libre < MINIMO_LIBRE_GB:
        raise SystemExit(f"Quedan {libre:.1f} GB libres. Se detuvo la prueba.")
    inicio = time.perf_counter()
    valor, capturas = None, []
    try:
        valor, obtenido, capturas = funcion()
        estado = "Correcta"
    except Exception as e:  # una falla se registra y no oculta los demas resultados
        estado, obtenido = "Falló", f"{type(e).__name__}: {str(e).splitlines()[0][:300]}"
    resultados.append({"id": codigo, "prueba": nombre, "esperado": esperado, "obtenido": obtenido,
                       "estado": estado, "segundos": round(time.perf_counter() - inicio, 1),
                       "capturas": capturas})
    print(f"[{estado}] {codigo} {nombre}: {obtenido}", flush=True)
    return valor


def foto(pagina, nombre: str, completa: bool = False) -> str:
    pagina.wait_for_timeout(1200)
    pagina.screenshot(path=SALIDA / f"{nombre}.png", full_page=completa)
    return f"{nombre}.png"


def fila_tablero(pagina, incidente_id: str, texto: str, captura: str) -> str:
    """Espera que el tablero muestre el texto en la fila del incidente."""
    pagina.bring_to_front()
    pagina.goto(URL)
    pagina.locator("#incidentes tr", has_text=incidente_id).filter(has_text=texto).wait_for(timeout=15_000)
    pagina.locator("#incidentes").scroll_into_view_if_needed()
    return foto(pagina, captura)


def bot(incidente_id: str, visible: bool) -> int:
    comando = [sys.executable, "-m", "rpa.bot", "--incidente", incidente_id]
    entorno = os.environ | {"RPA_SALIDAS": str(SALIDA / "rpa"), "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(comando + (["--visible"] if visible else []), cwd=RAIZ, env=entorno,  # nosec B603
                          stdout=subprocess.DEVNULL, timeout=90).returncode


def abrir_chatbot(pagina, incidente_id: str) -> None:
    pagina.bring_to_front()
    pagina.goto(CHATBOT)
    pagina.get_by_text("Asistente de incidentes").first.wait_for(timeout=60_000)
    pagina.wait_for_timeout(2500)
    pagina.locator("[data-testid=stSelectbox] input").first.click()
    pagina.get_by_role("option", name=incidente_id).click()
    pagina.wait_for_selector(f"text={incidente_id} ·", timeout=20_000)
    pagina.wait_for_timeout(1500)


def escribir_nota(pagina, nota: str) -> None:
    cuadro = pagina.locator("[data-testid=stChatInput] textarea")
    cuadro.fill(nota)
    cuadro.press("Enter")


def enviar_propuesta(pagina, incidente_id: str) -> None:
    comprobar(incidente(incidente_id)["estado"] == "CON_FICHA", "Se registró antes de pulsar el botón")
    pagina.get_by_role("button", name="Enviar propuesta para aprobación").click()
    pagina.wait_for_selector("text=Pendiente de aprobación", timeout=30_000)
    comprobar(incidente(incidente_id)["estado"] == "PROPUESTO", incidente(incidente_id)["estado"])


def iniciar_n8n(pagina, incidente_id: str, esperado: str) -> int:
    """Envia el primer formulario. Reintenta solo si el control detuvo al agente."""
    for intento in range(1, INTENTOS_N8N + 1):
        pagina.bring_to_front()
        pagina.goto(FORMULARIO)
        pagina.locator("input[type=text]").first.fill(incidente_id)
        pagina.locator("button[type=submit], #submit-btn").first.click()
        fin = pagina.locator("select").or_(pagina.get_by_text("Excepción registrada")).or_(
            pagina.get_by_text("Sin cambios")).first
        fin.wait_for(timeout=120_000)
        if not pagina.get_by_text("el agente no consultó").count():
            pagina.locator(esperado).first.wait_for(timeout=5_000)
            return intento
        foto(pagina, f"intento_{incidente_id}_{intento}_sin_consulta")
    raise RuntimeError(f"El agente no usó su herramienta en {INTENTOS_N8N} intentos")


def decidir(pagina, decision: str, mensaje: str | re.Pattern) -> None:
    pagina.locator("input[type=text]").first.fill(APROBADOR)
    pagina.locator("select").select_option(label=decision)
    pagina.wait_for_timeout(800)
    foto(pagina, f"decision_{decision}")
    pagina.locator("button[type=submit], #submit-btn").first.click()
    pagina.get_by_text(mensaje).first.wait_for(timeout=60_000)


def pruebas(contexto, visible: bool) -> None:
    tablero, chat, n8n = contexto.new_page(), contexto.new_page(), contexto.new_page()

    def normal():
        antes = len(api("/api/incidentes"))
        lectura = publicar("RACK-01", 27.0)
        tablero.bring_to_front()
        tablero.goto(URL)
        fila = tablero.locator("#lecturas tr", has_text=lectura["lectura_id"])
        fila.filter(has_text="Normal").wait_for(timeout=15_000)
        comprobar(lectura["incidente_id"] is None and len(api("/api/incidentes")) == antes,
                  "Se abrió un incidente")
        return True, f"Normal. Había {antes} incidentes y hay {antes}", [foto(tablero, "01_lectura_normal")]
    caso("N01", "Lectura de 27,0 °C en el tablero", "Guardar la lectura, sin incidente", normal)

    def limite():
        antes = len(api("/api/incidentes"))
        lectura = publicar("RACK-01", 30.0)
        tablero.bring_to_front()
        tablero.goto(URL)
        tablero.locator("#lecturas tr", has_text=lectura["lectura_id"]).filter(
            has_text="Normal").wait_for(timeout=15_000)
        comprobar(lectura["incidente_id"] is None and len(api("/api/incidentes")) == antes,
                  "Se abrió un incidente")
        return True, "Normal, sin incidente", [foto(tablero, "02_limite_30")]
    caso("N02", "Lectura de 30,0 °C en el tablero", "Guardar la lectura, sin incidente", limite)

    def alerta():
        lectura = publicar("RACK-01", 31.2)
        codigo = lectura["incidente_id"]
        comprobar(bool(codigo), "No se abrió un incidente")
        comprobar(codigo not in AJENOS, f"{codigo} no es nuevo. No se usará")
        return codigo, f"{codigo} en ABIERTO", [fila_tablero(tablero, codigo, "ABIERTO", "03_alerta")]
    inc = caso("N03", "Lectura de 31,2 °C en el tablero", "Alerta e incidente nuevo", alerta)

    def catalogo(equipo: str, selector: str, texto: str, captura: str):
        tablero.bring_to_front()
        tablero.goto(f"{URL}/catalogo")
        tablero.fill("#equipo", equipo)
        tablero.click("#buscar")
        tablero.locator(selector).filter(has_text=texto).wait_for(timeout=10_000)
        return True, texto, [foto(tablero, captura)]
    caso("N04", "Buscar RACK-01 en el catálogo", "Mostrar su ficha",
         lambda: catalogo("RACK-01", "#ficha", "LAB-02", "04_catalogo_rack01"))
    caso("N05", "Buscar RACK-99 en el catálogo", "Avisar que no hay ficha",
         lambda: catalogo("RACK-99", "#sin-resultado", "No hay ficha para RACK-99", "05_catalogo_rack99"))

    def ficha(codigo: str, captura: str):
        salida = bot(codigo, visible)
        datos = incidente(codigo)
        comprobar(salida == 0 and datos["estado"] == "CON_FICHA", f"Código {salida}, {datos['estado']}")
        comprobar(datos["ficha"]["equipo_id"] == datos["equipo_id"], "La ficha es de otro equipo")
        return True, f"{datos['ficha']['ubicacion']} / {datos['ficha']['cola_atencion']}", [
            fila_tablero(tablero, codigo, "LAB-02", captura)]

    def contradictoria():
        abrir_chatbot(chat, inc)
        escribir_nota(chat, "El rack RACK-02 llegó a 31,2 grados.")
        chat.get_by_text("La nota menciona otro equipo").first.wait_for(timeout=60_000)
        comprobar(incidente(inc)["estado"] == "CON_FICHA", "El incidente cambió")
        return True, "Nota rechazada. El incidente no cambió", [foto(chat, "07_nota_rechazada")]

    def audio():
        abrir_chatbot(chat, inc)
        chat.locator("input[type=file]").first.set_input_files(str(AUDIO))
        chat.get_by_role("button", name="Transcribir y procesar").click(timeout=20_000)
        chat.get_by_text("JSON validado").wait_for(timeout=120_000)
        nota = chat.locator("[data-testid=stChatMessageContent]").first.inner_text().strip()
        fotos = [foto(chat, "08_audio_y_json", True)]
        enviar_propuesta(chat, inc)
        return True, f"Nota: {nota} Estado: PROPUESTO", fotos + [foto(chat, "09_propuesta_enviada", True)]

    def sin_aprobar():
        r = httpx.post(f"{URL}/api/incidentes/{inc}/ticket", timeout=10)
        comprobar(r.status_code == 409 and incidente(inc)["ticket"] is None, f"HTTP {r.status_code}")
        return True, f"HTTP 409: {r.json()['detail']}", [
            fila_tablero(tablero, inc, "PROPUESTO", "10_sin_aprobacion_sin_ticket")]

    def aprobar():
        intento = iniciar_n8n(n8n, inc, "select")
        fotos = [foto(n8n, "11_n8n_formulario")]
        decidir(n8n, "aprobar", re.compile(r"^Ticket TCK-\d+ creado$"))
        datos = incidente(inc)
        ticket = datos["ticket"]
        comprobar(datos["estado"] == "TICKET_CREADO" and ticket is not None, datos["estado"])
        comprobar((ticket["incidente_id"], ticket["lectura_id"], ticket["equipo_id"]) ==
                  (inc, datos["lectura_id"], datos["equipo_id"]) and
                  datos["ficha"]["equipo_id"] == datos["equipo_id"], "Los ID no coinciden")
        detalle = [e["detalle"] for e in api(f"/api/eventos?incidente_id={inc}") if e["tipo"] == "APROBADO"]
        comprobar(detalle == [f"Decisión de {APROBADOR}"], str(detalle))
        fotos += ["decision_aprobar.png", foto(n8n, "12_n8n_ticket_decision_de_script"),
                  fila_tablero(tablero, inc, ticket["ticket_id"], "13_tablero_ticket")]
        return True, (f"{ticket['ticket_id']} creado en el intento {intento}. Los ID coinciden. "
                      f"Decisión: {APROBADOR}"), fotos

    if inc:
        if caso("N06", "El bot busca la ficha en Chrome", "Ficha de RACK-01 asociada",
                lambda: ficha(inc, "06_ficha_del_bot")):
            caso("N07", "Nota sobre RACK-02 en el chatbot", "Rechazarla sin cambiar el caso", contradictoria)
            if caso("N08", "Audio y JSON en el chatbot (voz sintética)", "JSON válido y propuesta", audio):
                caso("N09", "Pedir el ticket sin aprobación", "Rechazarlo con el código 409", sin_aprobar)
                caso("N10", "Aprobación en n8n (decide el script)", "Ticket con los mismos ID", aprobar)

    def rechazar():
        codigo = publicar("RACK-01", 31.2)["incidente_id"]
        comprobar(codigo not in AJENOS, f"{codigo} no es nuevo")
        comprobar(bot(codigo, visible) == 0, "El bot no encontró la ficha")
        abrir_chatbot(chat, codigo)
        escribir_nota(chat, "El rack RACK-01 llegó a 31,2 grados.")
        chat.get_by_text("JSON validado").wait_for(timeout=120_000)
        fotos = [foto(chat, "14_nota_escrita_y_json", True)]
        enviar_propuesta(chat, codigo)
        intento = iniciar_n8n(n8n, codigo, "select")
        decidir(n8n, "rechazar", "Propuesta rechazada")
        fotos += ["decision_rechazar.png", foto(n8n, "15_n8n_rechazo_decision_de_script")]
        r = httpx.post(f"{URL}/api/incidentes/{codigo}/ticket", timeout=10)
        datos = incidente(codigo)
        comprobar(datos["estado"] == "RECHAZADO" and datos["ticket"] is None and r.status_code == 409,
                  f"{datos['estado']}, HTTP {r.status_code}")
        return codigo, f"{codigo} en RECHAZADO, sin ticket (intento {intento}; pedido posterior: HTTP 409)", \
            fotos + [fila_tablero(tablero, codigo, "RECHAZADO", "16_tablero_rechazo")]
    caso("N11", "Nota escrita y rechazo en n8n (decide el script)", "Rechazo registrado, sin ticket", rechazar)

    def excepcion():
        codigo = publicar("RACK-99", 31.2)["incidente_id"]
        comprobar(codigo not in AJENOS, f"{codigo} no es nuevo")
        salida = bot(codigo, visible)
        datos = incidente(codigo)
        comprobar(salida == 2 and datos["estado"] == "EN_REVISION" and datos["ficha"] is None,
                  f"Código {salida}, {datos['estado']}")
        return codigo, f"{codigo} en EN_REVISION, sin ficha. Código del bot: 2", [
            fila_tablero(tablero, codigo, "EN_REVISION", "17_excepcion_rack99")]
    exc = caso("N12", "El bot busca RACK-99", "Excepción y revisión, sin otra ficha", excepcion)

    def excepcion_agente():
        intento = iniciar_n8n(n8n, exc, "text=Excepción registrada")
        datos = incidente(exc)
        eventos = [e["detalle"] for e in api(f"/api/eventos?incidente_id={exc}") if e["tipo"] == "EXCEPCION"]
        comprobar(datos["estado"] == "EN_REVISION" and datos["ticket"] is None and
                  any(d.startswith("[agente]") for d in eventos), str(eventos))
        return True, f"Excepción del agente registrada en el intento {intento}, sin ticket", [
            foto(n8n, "18_n8n_excepcion")]
    if exc:
        caso("N13", "Caso de RACK-99 en n8n", "Excepción del agente, sin ticket", excepcion_agente)

    def filtro():
        tablero.bring_to_front()
        tablero.goto(URL)
        tablero.locator("#filtro option[value='RACK-99']").wait_for(state="attached", timeout=15_000)
        tablero.select_option("#filtro", "RACK-99")
        tablero.wait_for_function(
            "[...document.querySelectorAll('#lecturas tr')].every(f => f.cells[1]?.textContent === 'RACK-99')")
        return True, f"{tablero.locator('#lecturas tr').count()} lecturas, todas de RACK-99", [
            foto(tablero, "19_filtro_rack99")]
    caso("N14", "Filtrar el historial del tablero", "Mostrar solo RACK-99", filtro)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--oculto", action="store_true", help="no muestra Chrome")
    visible = not p.parse_args().oculto
    if not AUDIO.is_file():
        sys.exit(f"No se encontró el audio: {AUDIO}")
    for url in (f"{URL}/salud", FORMULARIO, "http://127.0.0.1:8081/health", "http://127.0.0.1:8082/"):
        try:
            httpx.get(url, timeout=15).raise_for_status()
        except httpx.HTTPError as e:
            sys.exit(f"No responde {url}. Inicie los contenedores. ({e})")
    existentes = {i["incidente_id"]: i for i in api("/api/incidentes")}
    ajenos = {c: existentes.get(c) for c in AJENOS}
    if None in ajenos.values():
        sys.exit("Faltan los incidentes INC-001 a INC-005. No se ejecutó la prueba para no usarlos por error.")
    if SALIDA.exists() and any(SALIDA.iterdir()):
        sys.exit(f"{SALIDA} ya tiene resultados. Muévalos antes de repetir la prueba.")
    SALIDA.mkdir(parents=True, exist_ok=True)

    inicio = datetime.now().astimezone().isoformat(timespec="seconds")
    chatbot = subprocess.Popen(  # nosec B603
        [sys.executable, "-m", "streamlit", "run", "chatbot/app.py", "--server.address", "127.0.0.1",
         "--server.port", str(PUERTO_CHATBOT), "--server.headless", "true"],
        cwd=RAIZ, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    detenida = None
    try:
        with sync_playwright() as pw:
            navegador = pw.chromium.launch(channel=os.getenv("RPA_NAVEGADOR", "chrome"),
                                           headless=not visible, slow_mo=150 if visible else 0)
            version = navegador.version
            contexto = navegador.new_context(viewport={"width": 1200, "height": 850}, locale="es-PE")
            for _ in range(40):
                try:
                    httpx.get(f"{CHATBOT}/_stcore/health", timeout=3).raise_for_status()
                    break
                except httpx.HTTPError:
                    time.sleep(1)
            else:
                raise SystemExit("El chatbot no inició a tiempo.")
            pruebas(contexto, visible)
            navegador.close()
    except SystemExit as e:
        detenida = str(e)
    finally:
        chatbot.terminate()
        chatbot.wait(timeout=15)

    intactos = {c: incidente(c) for c in AJENOS} == ajenos
    resultados.append({"id": "N15", "prueba": "INC-001 a INC-005 antes y después", "esperado": "Sin cambios",
                       "obtenido": "Sin cambios" if intactos else "Hay cambios",
                       "estado": "Correcta" if intactos else "Falló", "segundos": 0, "capturas": []})
    correctas = sum(r["estado"] == "Correcta" for r in resultados)
    nuevos = [i for i in api("/api/incidentes") if i["incidente_id"] not in existentes]
    (SALIDA / "resultados.json").write_text(json.dumps({
        "inicio": inicio, "fin": datetime.now().astimezone().isoformat(timespec="seconds"),
        "navegador": f"Google Chrome {version}" if resultados[:-1] else None, "detenida": detenida,
        "aclaracion": "Un script hizo toda la prueba con IA local real y voz sintética. Las decisiones "
                      f"se registraron como «{APROBADOR}»: no son aprobaciones humanas. No es el KPI ni P02.",
        "resumen": f"{correctas} de {len(resultados)} correctas", "resultados": resultados,
        "incidentes_creados": nuevos}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{correctas} de {len(resultados)} correctas. {detenida or ''}")
    sys.exit(0 if correctas == len(resultados) and not detenida else 1)


if __name__ == "__main__":
    main()
