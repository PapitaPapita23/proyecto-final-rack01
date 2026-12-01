# Monitoreo de temperatura de RACK-01

Proyecto final de Herramientas de Desarrollo Profesional TIC (UTP), caso 1. Los datos son ficticios.

Una lectura mayor que 30 °C abre un incidente. Un bot busca la ficha del rack, la IA prepara un JSON y un agente crea el ticket **solo después de que el encargado aprueba**. Todo queda unido por `equipo_id`, `lectura_id` e `incidente_id`.

```text
Sensor simulado --HTTP--> Servicio + SQLite --> Tablero
                              ^    ^    ^
        Bot RPA (catálogo web)|    |    | Agente n8n: consulta, aprobación y ticket
                                   |
                Chatbot (nota de voz o texto -> JSON validado)
```

**Más información:** [documentación técnica](docs/DOCUMENTACION_TECNICA.md) y [plan y resultados de las pruebas](docs/PRUEBAS.md).

## Qué se necesita

| Para | Hace falta |
|---|---|
| Servicio y n8n | Docker con Compose |
| Sensor, bot, chatbot y KPI | Python 3.13 y Google Chrome (para Edge: `RPA_NAVEGADOR=msedge`) |
| IA y audio | Nada más: usa modelos locales, sin clave (unos 2,4 GB de descarga y unos 10 GB libres). También acepta otra API compatible con OpenAI |
| Pipeline | Repositorio en GitHub |

## Instalación (PowerShell)

```powershell
python -m venv .venv
```
```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt -r requirements-cliente.txt
```
```powershell
Copy-Item .env.example .env
```

El archivo ya viene listo para la IA local. Si usan otro proveedor, cambien la URL, la clave y los modelos. **No suban ese archivo.**

### Descargar los modelos (una vez)

```powershell
New-Item -ItemType Directory -Force modelos
```
```powershell
curl.exe -fL -o modelos/qwen2.5-1.5b-instruct-q4_k_m.gguf https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf
```
```powershell
curl.exe -fL -o modelos/ggml-small.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin
```
```powershell
Get-FileHash modelos/* -Algorithm SHA256
```

Los hash deben coincidir. Git ignora la carpeta `modelos/`.

| Archivo | SHA-256 |
|---|---|
| `qwen2.5-1.5b-instruct-q4_k_m.gguf` | `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` |
| `ggml-small.bin` | `1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b` |

## Cómo ejecutarlo

```powershell
docker compose -f compose.yml -f compose.ia.yml up -d --build
```

Si usan una API externa, basta con `docker compose up -d --build`.

- Tablero: http://127.0.0.1:8000
- Catálogo de práctica: http://127.0.0.1:8000/catalogo
- n8n: http://localhost:5678
- API local de chat: http://127.0.0.1:8081/v1
- API local de audio: http://127.0.0.1:8082/v1

Sin Docker se puede probar el servicio, pero **la entrega exige mostrarlo en un contenedor**:

```powershell
.\.venv\Scripts\python -m uvicorn servicio.app:app --port 8000
```

### Configurar n8n (una vez)

1. Entren a n8n y creen la cuenta local.
2. Importen `agente/flujo_n8n.json`.
3. En **Modelo de chat**, creen una credencial de tipo OpenAI con su clave. Para la IA local, la *Base URL* es `http://llm:8081/v1`, el modelo es `qwen2.5-1.5b-instruct` y como clave sirve cualquier texto. Con otro proveedor, usen sus datos.
4. Si n8n no corre con Compose, cambien `url_servicio` en **Configuración** a `http://127.0.0.1:8000`.
5. Publiquen el flujo y abran http://localhost:5678/form/ticket-rack.

Las credenciales se quedan en n8n y no se incluyen en el archivo exportado.

## Demostración

**P01, lectura normal.** No debe abrir un incidente.

```powershell
.\.venv\Scripts\python -m iot.simulador --temperatura 27
```

**P02, fuera de umbral.** Para que el primer incidente sea INC-001, empiecen con la base vacía. `docker compose down -v` la vacía, pero **también borra la cuenta y los flujos de n8n**.

```powershell
.\.venv\Scripts\python -m iot.simulador
```
```powershell
.\.venv\Scripts\python -m rpa.bot --incidente INC-001 --visible
```
```powershell
.\.venv\Scripts\python -m streamlit run chatbot/app.py --server.address 127.0.0.1
```

En el chatbot graben «El rack RACK-01 llegó a 31,2 grados», revisen el JSON y envíen la propuesta. Después abran el formulario de n8n, escriban `INC-001` y registren la decisión.

**Envíen primero la propuesta desde el chatbot.** Si abren el flujo antes, n8n manda el incidente a revisión. Si aparece «el agente no consultó», el incidente no cambió y pueden intentarlo de nuevo.

**P03, equipo inexistente.** Usen el ID que devuelva el primer comando. El incidente debe quedar en `EN_REVISION`.

```powershell
.\.venv\Scripts\python -m iot.simulador --equipo RACK-99 --temperatura 31.2
```
```powershell
.\.venv\Scripts\python -m rpa.bot --incidente INC-002 --visible
```

El bot termina con código 2 cuando registra una excepción. Es lo esperado.

## Comparar los prompts

```powershell
.\.venv\Scripts\python -m ia.comparar
```

Hace 12 llamadas: 2 casos × 2 variantes × 3 repeticiones. Guarda las respuestas en `evidencias/ia_comparacion.json`. El caso contradictorio es correcto cuando la validación lo **rechaza**. Lean también cada respuesta, porque puede rechazarse por otro motivo. La comparación reemplaza el archivo anterior.

El chatbot usa zero-shot por defecto. Antes de llamar a la IA, el código rechaza las notas que mencionan **con cifras** otro rack u otra temperatura, o un código desconocido. También revisa el resumen que devuelve la IA. No reconoce números escritos con palabras.

## Medir el KPI

`reducción (%) = (promedio manual − promedio automatizado) ÷ promedio manual × 100`

Siempre se usan RACK-01 y 31,2 °C. Repitan **tres veces** cada modalidad, con la misma persona y el mismo equipo:

```powershell
.\.venv\Scripts\python kpi/medir.py manual --operador "Nombre"
```

Para cada caso automatizado generen una lectura nueva, completen el flujo con la aprobación y usen el ID obtenido. El tiempo incluye la espera de la aprobación:

```powershell
.\.venv\Scripts\python kpi/medir.py auto --incidente INC-003
```
```powershell
.\.venv\Scripts\python kpi/medir.py calcular
```

**Asistente para los casos automatizados.** Hace los pasos técnicos, abre n8n y espera a que una persona decida. Si se crea el ticket, guarda el tiempo. Tarda menos que usar cada pantalla a mano, así que indiquen en el informe que midieron con este asistente:

```powershell
.\.venv\Scripts\python scripts/caso_automatizado.py
```

Por defecto usa una voz sintética. Para usar su propia nota, agreguen `--audio ruta\nota.wav`.

No editen los tiempos a mano: `kpi/mediciones.csv` es la evidencia.

## Pruebas, pipeline e IaC

```powershell
.\.venv\Scripts\python scripts/pipeline_local.py
```

Prueba completa en Chrome, con capturas. **Crea tres incidentes nuevos, y un script toma las decisiones, así que no son aprobaciones humanas.** Antes, lean [sus condiciones](evidencias/navegador/README.md):

```powershell
.\.venv\Scripts\python scripts/prueba_navegador.py
```

En GitHub, `.github/workflows/ci.yml` ejecuta las pruebas, Bandit y la validación de OpenTofu. **Solo si todo pasa**, construye la imagen y simula el despliegue. La rama `demo/fallo-umbral` cambia `>` por `>=`: la prueba de 30 °C falla y el despliegue se omite.

El pipeline local ejecuta esas mismas etapas con Docker, también la imagen, OpenTofu y el despliegue simulado. Se detiene en la primera falla.

Tarea repetible, con Docker en ejecución:

```powershell
docker build -t rack01-servicio:local .
```
```powershell
.\.venv\Scripts\python scripts/desplegar_simulado.py
```

El pipeline usa OpenTofu desde su imagen oficial. Si prefieren instalarlo, pueden validar la IaC dentro de `infra/`:

```bash
tofu fmt -check && tofu init && tofu validate && tofu plan
```

Después de `tofu apply`, Compose puede usar esa configuración desde la raíz:

```bash
docker compose --env-file infra/generado/servicio.env up -d
```

## Carpetas

| Carpeta | Contenido |
|---|---|
| `servicio/` | API, reglas, tablero y catálogo |
| `iot/` | Sensor simulado |
| `rpa/` | Bot web con Playwright (equivalente a UiPath). Sus resultados van a `rpa/salidas/`; para guardarlos como evidencia, usen `RPA_SALIDAS=evidencias/rpa` |
| `ia/`, `chatbot/` | Prompts, cadena, comparación y chatbot |
| `agente/` | Flujo exportado de n8n |
| `infra/` | IaC con OpenTofu |
| `docs/` | Documentación técnica, pruebas y diagrama |
| `kpi/` | Medición y cálculo |
| `evidencias/` | Resultados reales de las ejecuciones |

## Límites

- El servicio no tiene inicio de sesión. Por eso solo se publica en `127.0.0.1` y el nombre del aprobador no demuestra su identidad.
- El sensor, el catálogo y los tickets son de prueba.
- El modelo local es pequeño y se equivoca. El servicio compara los datos, pero el encargado debe revisar el resumen. Si usan un proveedor externo, recibirá las notas y los audios.
