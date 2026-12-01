# Documentación técnica

Prototipo de monitoreo de temperatura de RACK-01. Caso 1 del proyecto final de Herramientas de Desarrollo Profesional TIC. Versión del 1 de diciembre de 2026.

La instalación y los comandos de la demostración están en `README.md`. Las pruebas y sus resultados están en `docs/PRUEBAS.md`.

## 1. Qué hace

Cuando una lectura **supera 30 °C**, el servicio abre un incidente. Un bot busca la ficha del rack, la IA prepara una propuesta y una persona la aprueba o la rechaza. El ticket de prueba solo se crea si hay una aprobación registrada.

El sensor, el catálogo y los tickets son de prueba. El prototipo no se conecta a un rack ni a una mesa de ayuda reales.

## 2. Arquitectura

![Arquitectura](arquitectura.png)

El servicio es el punto común. Los demás componentes leen o registran los datos en él, y el servicio los compara en cada etapa.

| Componente | Tecnología | Archivo principal | Dónde se ejecuta |
|---|---|---|---|
| Servicio, tablero y catálogo | Python 3.13, FastAPI y SQLite | `servicio/app.py` | Contenedor, puerto 8000 |
| Sensor simulado | Python y HTTP | `iot/simulador.py` | Computadora |
| Bot RPA | Playwright con Google Chrome | `rpa/bot.py` | Computadora |
| Chatbot | Streamlit | `chatbot/app.py` | Computadora, puerto 8501 |
| Agente | n8n 2.50.5 | `agente/flujo_n8n.json` | Contenedor, puerto 5678 |
| IA de texto | llama.cpp con Qwen2.5 1.5B Instruct | `compose.ia.yml` | Contenedor, puerto 8081 |
| Transcripción | whisper.cpp con Whisper small | `compose.ia.yml` | Contenedor, puerto 8082 |
| KPI | Python | `kpi/medir.py` | Computadora |

Compose publica los puertos de los contenedores solo en `127.0.0.1`: no se puede entrar a ellos desde otra computadora.

## 3. Datos

### Identificadores

| ID | Ejemplo | Para qué sirve |
|---|---|---|
| `equipo_id` | `RACK-01` | Identifica el rack. El formato es `RACK-` y dos cifras. |
| `lectura_id` | `LEC-20261201-121955-026156` | Identifica una medición. |
| `incidente_id` | `INC-001` | Identifica un caso. |
| `ticket_id` | `TCK-001` | Identifica el ticket. El ticket también guarda los otros tres ID. |

### Tablas de SQLite

| Tabla | Contenido | Regla |
|---|---|---|
| `lecturas` | Equipo, temperatura, hora de la medición, hora de recepción y alerta | No se repite `lectura_id` |
| `incidentes` | Lectura, equipo, temperatura, hora de detección, estado, ficha y propuesta | Un incidente por lectura, como máximo |
| `tickets` | Incidente, contenido y hora de creación | Un ticket por incidente, como máximo |
| `eventos` | Hora, incidente, equipo, tipo y detalle | Historial del caso |

Cada operación se hace en una sola transacción. Si algo falla, no se guarda nada a medias.

### JSON de la propuesta

```json
{
  "equipo_id": "RACK-01",
  "temperatura_c": 31.2,
  "resumen": "El equipo RACK-01 alcanzó 31,2 grados.",
  "cola_atención": "Soporte de infraestructura"
}
```

Los cuatro campos son obligatorios y no se acepta ninguno más.

## 4. Estados de un incidente

```text
ABIERTO -> CON_FICHA -> PROPUESTO -> APROBADO -> TICKET_CREADO
                                 \-> RECHAZADO

Una excepción cambia cualquier caso que no esté cerrado a EN_REVISION.
```

| Estado | Qué pasó | Qué puede pasar después |
|---|---|---|
| `ABIERTO` | La lectura superó 30 °C | El bot registra la ficha |
| `CON_FICHA` | La ficha coincide con el equipo | Se registra la propuesta |
| `PROPUESTO` | El JSON coincide con la lectura y la ficha | Se registra la decisión |
| `APROBADO` | Se registró la decisión de aprobar | Se crea el ticket |
| `TICKET_CREADO` | El ticket está registrado | Caso cerrado |
| `RECHAZADO` | Se registró la decisión de rechazar | Caso cerrado, sin ticket |
| `EN_REVISION` | Hubo una excepción | Lo revisa una persona. El prototipo no permite reabrirlo |

`TICKET_CREADO` y `RECHAZADO` son estados cerrados: una excepción ya no puede cambiarlos.

## 5. API del servicio

| Método y ruta | Función | Respuestas principales |
|---|---|---|
| `GET /salud` | Estado, umbral y zona horaria | 200 |
| `POST /api/lecturas` | Guarda una lectura y abre un incidente si hay alerta | 201; 409 si el ID ya existe con otros datos |
| `GET /api/lecturas` | Últimas 200 lecturas; se puede filtrar con `equipo_id` | 200 |
| `GET /api/incidentes` | Lista de incidentes | 200 |
| `GET /api/incidentes/{id}` | Datos de un incidente | 200; 404 si no existe |
| `POST /api/incidentes/{id}/ficha` | Guarda la ficha del bot | 200; 409 si es de otro equipo o el estado no corresponde |
| `POST /api/incidentes/{id}/propuesta` | Comprueba y guarda el JSON de la IA | 200; 409 si el estado no corresponde; 422 si los datos no son válidos o no coinciden |
| `POST /api/incidentes/{id}/decision` | Registra si se aprueba o se rechaza | 200; 409 si el estado no corresponde |
| `POST /api/incidentes/{id}/ticket` | Crea el ticket | 200; **409 si no hay una aprobación registrada** |
| `POST /api/excepciones` | Registra el problema y, si el incidente existe, lo envía a revisión | 201; 409 si el caso está cerrado o el equipo no coincide |
| `GET /api/eventos` | Historial; se puede filtrar con `incidente_id` | 200 |
| `GET /` y `GET /catalogo` | Tablero y catálogo de práctica | 200 |

Las rutas que reciben datos responden 422 si el formato no es válido. Con el servicio encendido, FastAPI muestra la documentación interactiva en http://127.0.0.1:8000/docs. **El botón «Execute» puede cambiar datos reales del prototipo.**

## 6. Reglas y controles

| Regla | Dónde está |
|---|---|
| Hay alerta si la temperatura es **mayor** que el umbral. Con 30,0 °C no hay alerta. | `servicio/reglas.py` |
| Una lectura repetida no abre otro incidente. | `POST /api/lecturas` |
| No se acepta la ficha de otro equipo. | `POST .../ficha` |
| El equipo, la temperatura y la cola de la propuesta deben coincidir con la lectura y la ficha. | `ia/cadena.py` y `POST .../propuesta` |
| No se crea un ticket sin una aprobación registrada. | `POST .../ticket` |
| Repetir el pedido no crea otro ticket. | `POST .../ticket` |
| El flujo se detiene si el agente no usa su herramienta. | Nodo «¿Consultó el incidente?» de n8n |

La regla de aprobación está en el servicio, no en el prompt. Por eso también se aplica si el modelo se equivoca.

## 7. IA y chatbot

1. Si la nota es de voz, la API de audio la transcribe. Una nota escrita sigue el mismo flujo desde el paso 2.
2. El código revisa la nota **antes de llamar a la IA de texto**. La rechaza si menciona con cifras otro rack u otra temperatura, o si tiene un código desconocido, como `RAG-01`.
3. La IA extrae los datos y escribe el resumen. El código comprueba el JSON, compara los datos y revisa el resumen con el mismo control.
4. La IA clasifica la prioridad y después sugiere una acción. El código comprueba el formato de ambas respuestas.
5. El chatbot muestra el resultado. Solo se registra cuando una persona pulsa **Enviar propuesta para aprobación**.

- **Prompts:** están en `ia/prompts/`, con la versión en el nombre. Usan instrucciones, etiquetas para separar los datos y un esquema JSON. El símbolo `<` se reemplaza en los datos para que una nota no pueda cerrar su etiqueta.
- **Variantes:** zero-shot y few-shot. El chatbot usa zero-shot por defecto. El motivo está en la sección 6 de `docs/PRUEBAS.md`.
- **Configuración del chat:** temperatura 0 y formato de respuesta JSON.
- **Audio:** Whisper recibe palabras del caso como ayuda, pero no el número del rack ni la temperatura.
- **Registro:** el chatbot guarda las transcripciones, propuestas y errores en `evidencias/chatbot_interacciones.jsonl`.

**Límites:** el control no reconoce números escritos con palabras. La prioridad, el motivo y la acción sugerida no se comparan con otra fuente y no forman parte del ticket. El resumen es texto libre y debe revisarlo el encargado.

## 8. Bot RPA

1. Obtiene el equipo a partir del incidente, para no consultar otro por error.
2. Abre el catálogo en Chrome, escribe el ID y pulsa **Buscar**.
3. Lee la ficha en la página. No lee el archivo del catálogo.
4. Comprueba el ID y que no falten campos.
5. Guarda el resultado en JSON y CSV, una captura de la página y un registro.
6. Envía la ficha al servicio. Si no existe, está incompleta o falla la consulta web, registra una excepción.

Códigos de salida: **0** si la ficha es correcta y **2** si se registró una excepción.

La tarea es adecuada para RPA porque se repite, sigue reglas fijas y su resultado se puede comprobar. La decisión de crear el ticket la conserva el encargado.

## 9. Agente de n8n

El flujo tiene 17 nodos y sigue estos pasos:

1. El formulario recibe el `incidente_id`.
2. El agente usa la herramienta `consultar_incidente` y resume el caso.
3. El nodo «¿Consultó el incidente?» comprueba que usó la herramienta. Si no la usó, el flujo termina sin cambios.
4. «Comprobar estado» consulta otra vez el servicio, sin depender de la respuesta del modelo.
5. Si el caso está listo, aparece el formulario de decisión. Si no, el flujo registra una excepción.
6. Si se aprueba, el flujo registra la decisión y crea el ticket. Si se rechaza, registra el rechazo y termina sin ticket.

El archivo exportado no incluye credenciales. La forma de configurarlas está en `README.md`.

Una persona también puede decidir desde el chatbot. Las dos opciones usan la misma API y siguen las mismas reglas, pero para mostrar el agente se debe usar n8n.

## 10. DevOps e infraestructura como código

- **Imagen:** el `Dockerfile` usa Python 3.13. El servicio no se ejecuta como administrador y tiene una comprobación de estado.
- **Compose:** `compose.yml` inicia el servicio y n8n. `compose.ia.yml` agrega las dos API de IA, con las imágenes fijadas por su identificador (digest). Los datos se guardan en dos volúmenes.
- **Pipeline de GitHub:** tres trabajos hacen las pruebas, el control de seguridad y la validación de la IaC. El cuarto construye la imagen y simula el despliegue **solo si pasan los otros tres**.
- **Control de seguridad:** Bandit detiene el pipeline si encuentra problemas de gravedad media o alta. Otro paso, solo en GitHub, comprueba que no se haya subido `.env`.
- **Pipeline local:** `scripts/pipeline_local.py` ejecuta 10 etapas, una tras otra, y se detiene en la primera falla. También revisa el formato del archivo de GitHub Actions.
- **IaC:** `infra/main.tf` usa OpenTofu para definir el archivo con el umbral y la zona horaria. Solo acepta umbrales mayores que 0 y menores que 60 °C.
- **Prueba en Chrome:** `scripts/prueba_navegador.py` recorre el flujo y guarda capturas. Toma las decisiones como «Prueba automatizada (script)»; no son aprobaciones humanas. No forma parte del pipeline.
- **Tarea repetible:** `scripts/desplegar_simulado.py` inicia un contenedor temporal, prueba 30,0 y 31,2 °C, y lo borra al terminar.

## 11. Configuración y dependencias

Se configura en `.env`, que se crea a partir de `.env.example`. **Git ignora `.env` y ese archivo no se entrega.**

| Variable | Para qué sirve |
|---|---|
| `UMBRAL_TEMPERATURA_C` | Umbral de alerta, 30 por defecto |
| `ZONA_HORARIA` | `America/Lima` por defecto |
| `URL_SERVICIO` | Dirección del servicio |
| `IA_URL_BASE` e `IA_URL_AUDIO` | Direcciones de las API de chat y audio |
| `IA_API_KEY` | Con la IA local, un valor de relleno. No es una clave real |
| `IA_MODELO_CHAT` e `IA_MODELO_AUDIO` | Nombres de los modelos |

También se pueden definir estas variables de entorno al ejecutar el servicio o el bot: `RUTA_BD` (base de datos), `RPA_SALIDAS` (carpeta de resultados) y `RPA_NAVEGADOR` (navegador).

| Archivo | Dependencias |
|---|---|
| `requirements.txt` | FastAPI 0.165.0, Uvicorn 0.55.0, Pydantic 2.14.4 y tzdata 2026.6 |
| `requirements-cliente.txt` | HTTPX 0.29.0, Pydantic 2.14.4, tzdata 2026.6, Playwright 1.65.2 y Streamlit 1.67.0 |
| `requirements-dev.txt` | Las del servicio, HTTPX 0.29.0, pytest 9.2.0, Bandit 1.9.4 y check-jsonschema 0.40.0 |

La IA local no requiere una cuenta externa. Para configurar n8n se crea una cuenta local. Los modelos no están en el repositorio ni en el ZIP por su tamaño: `README.md` incluye los enlaces de descarga y los códigos SHA-256 para verificarlos.

## 12. Operación

Encender todo, sin borrar datos:

```powershell
docker compose -f compose.yml -f compose.ia.yml up -d
```

Ver el estado:

```powershell
docker compose -f compose.yml -f compose.ia.yml ps
```

Apagar sin borrar datos:

```powershell
docker compose -f compose.yml -f compose.ia.yml stop
```

**No use `docker compose down -v` si quiere conservar los datos.** La opción `-v` borra los incidentes y los datos de n8n.

| Problema | Qué hacer |
|---|---|
| El chatbot no se conecta con el servicio | Revise que los contenedores estén encendidos y recargue la página. |
| El chatbot no permite escribir una nota | El incidente debe estar en `CON_FICHA`. Si está en `ABIERTO`, ejecute el bot. |
| El chatbot rechaza la nota | Lea el motivo. La nota puede mencionar otro rack, otra temperatura o un código desconocido. |
| n8n dice que el agente no consultó | El incidente no cambió. Envíe el formulario otra vez. |
| n8n envió el caso a revisión | El incidente no existía o no estaba en `PROPUESTO`. Si fue porque faltaba la propuesta, cree una lectura nueva y envíe la propuesta antes de abrir n8n. |
| El bot termina con código 2 | Registró una excepción. Con RACK-99 es lo esperado. |
| El bot no puede cargar una biblioteca en Windows | Use una carpeta con una ruta corta y vuelva a crear `.venv`. |
| Docker falla por falta de espacio | Libere espacio en el disco sin borrar los volúmenes del proyecto. |

## 13. Decisiones técnicas

| Decisión | Motivo | Desventaja |
|---|---|---|
| HTTP en lugar de MQTT | Hay un solo emisor y un solo receptor. El sensor recibe la respuesta de inmediato. | MQTT sería mejor con muchos sensores. |
| SQLite | No necesita otro servidor y permite transacciones. | No está pensada para muchas escrituras al mismo tiempo. |
| Playwright como equivalente de UiPath | Usa la interfaz web y queda como código versionado. | Si cambia la página, hay que ajustar el bot. |
| IA local | No usa una clave real y las notas no salen de la computadora. | El modelo es pequeño y comete más errores. |
| Reglas en el servicio | Se aplican aunque se equivoque la IA o el agente. | Cambiar una regla requiere actualizar el servicio. |

## 14. Seguridad y límites

- **No hay inicio de sesión en el servicio.** El nombre del aprobador no demuestra su identidad ni que sea una persona. En la prueba aislada y en la prueba en Chrome, un script pudo aprobar. La mejora prioritaria es agregar inicio de sesión y permisos.
- Los puertos de los contenedores solo se abren en la misma computadora. Esto reduce el riesgo, pero no reemplaza el inicio de sesión.
- **El chatbot también permite aprobar.** Streamlit puede aceptar conexiones de la red local si el firewall lo permite. Para limitarlo a la misma computadora, agregue `--server.address 127.0.0.1` al comando que lo inicia.
- El repositorio no incluye `.env` ni las credenciales de n8n.
- Si se usa un proveedor externo de IA, este recibirá las notas, los audios y los datos del caso que se envían en los prompts.
- El prototipo no se probó con un rack real, con muchos usuarios ni con una carga alta.
