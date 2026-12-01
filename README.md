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

## Qué se necesita

| Para | Hace falta |
|---|---|
| Servicio y n8n | Docker con Compose |
| Sensor, bot, chatbot y KPI | Python 3.13 y Google Chrome (para Edge: `RPA_NAVEGADOR=msedge`) |
| IA y audio | Clave de una API compatible con OpenAI que ofrezca chat y transcripción |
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

Abran `.env` y completen la clave y los modelos. **No suban ese archivo.**

## Cómo ejecutarlo

```powershell
docker compose up -d --build
```

- Tablero: http://127.0.0.1:8000
- Catálogo de práctica: http://127.0.0.1:8000/catalogo
- n8n: http://localhost:5678

Sin Docker se puede probar el servicio, pero **la entrega exige mostrarlo en un contenedor**:

```powershell
.\.venv\Scripts\python -m uvicorn servicio.app:app --port 8000
```

### Configurar n8n (una vez)

1. Entren a n8n y creen la cuenta local.
2. Importen `agente/flujo_n8n.json`.
3. En **Modelo de chat**, creen una credencial de tipo OpenAI con su clave. En *Base URL* pongan el valor de `IA_URL_BASE` y en el modelo, el de `IA_MODELO_CHAT`.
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
.\.venv\Scripts\python -m streamlit run chatbot/app.py
```

En el chatbot graben «El rack RACK-01 llegó a 31,2 grados», revisen el JSON y envíen la propuesta. Después abran el formulario de n8n, escriban `INC-001` y registren la decisión.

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

Hace 12 llamadas: 2 casos × 2 variantes × 3 repeticiones. Guarda las respuestas en `evidencias/ia_comparacion.json`. El caso contradictorio es correcto cuando la validación lo **rechaza**.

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

No editen los tiempos a mano: `kpi/mediciones.csv` es la evidencia.

## Pruebas, pipeline e IaC

```powershell
.\.venv\Scripts\python scripts/pipeline_local.py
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
| `kpi/` | Medición y cálculo |
| `evidencias/` | Resultados reales de las ejecuciones |

## Límites

- El servicio no tiene inicio de sesión. Por eso solo se publica en `127.0.0.1` y el nombre del aprobador no demuestra su identidad.
- El sensor, el catálogo y los tickets son de prueba.
- La IA necesita internet y las notas se envían al proveedor elegido. No graben datos personales.
