# Plan y resultados de las pruebas

Prototipo de monitoreo de temperatura de RACK-01. Resultados del 1 de diciembre de 2026.

## 1. Resumen

| Prueba | Resultado | Evidencia |
|---|---|---|
| Pruebas automáticas | **37 de 37 correctas** | `evidencias/pipeline/local_version_final.txt` |
| Pipeline local | **10 de 10 etapas correctas** | `evidencias/pipeline/local_version_final.txt` |
| Componentes, sin cambiar incidentes | **10 de 10 comprobaciones correctas** | `evidencias/prueba_componentes.json` |
| Flujo completo en Google Chrome | **15 de 15 comprobaciones correctas. Decidió un script** | `evidencias/navegador/README.md` |
| P01, lectura normal | Correcta | `evidencias/p01_lectura_normal.json` |
| P02, fuera de umbral | **Correcta: una persona aprobó INC-001 en n8n y se creó TCK-002.** Se usó voz sintética | `evidencias/p02/README.md` |
| P03, excepción | Correcta | `evidencias/rpa/INC-002_RACK-99.json` |
| Bloqueo del pipeline | Correcto en local y en GitHub | `evidencias/pipeline/` |
| KPI | **Sin medir: 0 de 3 casos manuales y 0 de 3 automatizados** | `kpi/medir.py` |

**Video de respaldo:** [Final_Mija_Sebastian.mp4](https://drive.google.com/file/d/1WPSN1CUKX1x11WJP-Mk-uoJ2DfzxLwRw/view), de 7:29. Dura más que el máximo de 4 minutos de la guía; la demostración empieza en 3:38. El índice y lo que no muestra están en `evidencias/video/README.md`.

## 2. Entorno

- Windows 11, Python 3.13.2, pytest 9.2.0 y Google Chrome.
- Docker 29.10.1 y Compose 5.8.1. El servicio, n8n y la IA se ejecutaron en contenedores.
- IA local real: Qwen2.5 1.5B Instruct y Whisper small. **El audio es una voz sintética de Windows, no la voz de un integrante.**
- Las pruebas automáticas usan bases temporales y respuestas de IA fijas. Comprueban el código, **no la calidad del modelo**.

## 3. Cómo repetir las pruebas

Primero instale las dependencias como indica `README.md`.

Solo las pruebas automáticas, sin Docker:

```powershell
.\.venv\Scripts\python -m pytest -v
```

Pipeline completo. Docker debe estar encendido:

```powershell
.\.venv\Scripts\python scripts/pipeline_local.py
```

Prueba completa en Chrome. Antes, lea las condiciones de `evidencias/navegador/README.md`:

```powershell
.\.venv\Scripts\python scripts/prueba_navegador.py
```

Esa prueba crea tres incidentes nuevos, y **un script toma las decisiones**.

Los comandos de P01, P02 y P03 están en `README.md`. **Crean lecturas o incidentes reales en el prototipo.**

## 4. Pruebas automáticas

Son 21 funciones. Algunas se repiten con distintos datos, así que en total son 37 casos. **Todos pasaron.**

### Servicio: 17 casos (`tests/test_servicio.py`)

| Prueba | Casos | Qué comprueba |
|---|---|---|
| `test_30_grados_no_dispara_alerta` | 1 | Con 30,0 °C se guarda la lectura y no se abre un incidente. |
| `test_31_2_grados_si_dispara_alerta` | 1 | Con 31,2 °C se abre INC-001. |
| `test_p01_27_grados_solo_queda_en_historial` | 1 | Con 27,0 °C solo se guarda la lectura. |
| `test_cinco_lecturas_generan_un_solo_incidente` | 1 | De las cinco lecturas del caso, solo la de 31,2 °C abre un incidente. |
| `test_reintento_no_duplica_y_cambio_de_datos_se_rechaza` | 1 | Repetir una lectura no crea otro incidente. Si cambian sus datos, responde 409. |
| `test_dos_alertas_conservan_su_propia_lectura` | 1 | Dos alertas seguidas no se mezclan. |
| `test_flujo_completo_mantiene_los_ids` | 1 | Los ID coinciden hasta el ticket. Sin aprobación responde 409 y repetir el pedido devuelve el mismo ticket. |
| `test_rechazo_impide_el_ticket` | 1 | Un caso rechazado no crea un ticket. |
| `test_nunca_se_usa_la_ficha_de_otro_equipo` | 1 | Se rechaza la ficha de otro rack. |
| `test_p03_excepcion_deriva_a_revision` | 1 | La excepción envía el caso a revisión y no se puede crear el ticket. |
| `test_json_de_ia_incorrecto_se_rechaza` | 5 | Se rechazan otro equipo, otra temperatura, otra cola, un campo extra y un resumen vacío. |
| `test_excepcion_de_incidente_desconocido_queda_registrada` | 1 | También se registra la excepción de un ID que no existe. |
| `test_catalogo_solo_acepta_id_exacto_y_escapa_html` | 1 | El catálogo exige el ID exacto y no inserta el código HTML recibido. |

### IA: 20 casos (`tests/test_ia.py`)

| Prueba | Casos | Qué comprueba |
|---|---|---|
| `test_cadena_usa_la_salida_de_cada_paso` | 1 | Cada paso recibe el resultado del anterior. |
| `test_respuesta_incorrecta_detiene_la_cadena` | 4 | Una respuesta con datos incorrectos o incompletos detiene la cadena. |
| `test_sin_ficha_no_se_llama_a_la_ia` | 1 | Si no hay ficha, no se llama a la IA. |
| `test_la_nota_no_puede_cerrar_su_etiqueta` | 1 | La nota no puede cerrar su etiqueta en el prompt. |
| `test_las_variantes_comparten_reglas_y_no_incluyen_la_respuesta` | 1 | Las dos variantes tienen las mismas reglas y los ejemplos no dan la respuesta. |
| `test_nota_contradictoria_se_rechaza_sin_llamar_a_la_ia` | 5 | Se rechazan otro rack, otra temperatura y el código RAG-01. |
| `test_nota_coherente_se_acepta` | 5 | Se aceptan distintas formas de escribir una nota válida. |
| `test_resumen_incorrecto_de_la_ia_se_rechaza` | 2 | Se rechaza un resumen con RAG-01 o RACK-02. |

## 5. Pipeline

### Ejecución local de la versión final

| Etapa | Resultado |
|---|---|
| 1. Pruebas | 37 de 37 correctas |
| 2. Seguridad con Bandit | Sin problemas de gravedad media o alta |
| 3. IaC: formato | Correcto |
| 3. IaC: inicio | Correcto |
| 3. IaC: validación | Correcta |
| 3. IaC: plan | Correcto: 1 recurso por crear |
| 3. Compose | Correcto |
| 3. Esquema del workflow | Correcto |
| 4. Construir la imagen | Correcto |
| 4. Despliegue simulado | Correcto: 30,0 °C no abrió un incidente y 31,2 °C sí |

Bandit mostró una advertencia repetida sobre un comentario `nosec` que no hacía falta en esa línea. No es una vulnerabilidad y no detuvo el pipeline.

### GitHub Actions

| Ejecución | Qué se probó | Resultado |
|---|---|---|
| [#1, `main`](https://github.com/PapitaPapita23/proyecto-final-rack01/actions/runs/46703237367) | Regla correcta, `>` | Los 4 trabajos pasaron |
| [#2, `demo/fallo-umbral`](https://github.com/PapitaPapita23/proyecto-final-rack01/actions/runs/46703240232) | Error intencional, `>=` | **Fallaron 2 de 25 pruebas y GitHub omitió el trabajo 4** |
| [#4, `main`](https://github.com/PapitaPapita23/proyecto-final-rack01/actions/runs/46712288105) | Control de las notas | 33 de 33 pruebas correctas |
| [#6, `main`](https://github.com/PapitaPapita23/proyecto-final-rack01/actions/runs/46720830982) | Control de códigos y del resumen | 37 de 37 pruebas correctas |
| [#8, `demo/fallo-umbral`](https://github.com/PapitaPapita23/proyecto-final-rack01/actions/runs/46761026597) | El mismo error, en la rama publicada otra vez | **Fallaron las pruebas y GitHub omitió el trabajo 4** |
| [#9, `main`](https://github.com/PapitaPapita23/proyecto-final-rack01/actions/runs/46761028127) | El mismo código, en la rama publicada otra vez | Los 4 trabajos pasaron, con 37 pruebas |

Las ejecuciones #1, #2 y #8 tienen 25 pruebas. Las demás se agregaron después. Después de las ejecuciones #1 a #7 se cambiaron los mensajes de los commits y se volvieron a publicar las dos ramas. El código no cambió, pero los commits tienen otros identificadores. Por eso las ejecuciones #1 a #7 muestran los identificadores anteriores.

## 6. Comparación de prompts

Se probaron dos notas, una correcta y otra que mencionaba RACK-02. Cada variante procesó cada nota tres veces. La nota contradictoria cuenta como correcta si se rechaza.

| Variante | Resultado | Qué pasó |
|---|---|---|
| Zero-shot | 3 de 6 | Respetó el formato las 6 veces, pero **aceptó las 3 notas contradictorias**. |
| Few-shot | 3 de 6 | **Falló en el formato las 6 veces**: escribió `cola_atencion` sin tilde. También dijo que 31,2 °C estaba por debajo del umbral. |

**No es un empate real.** Few-shot obtuvo sus tres aciertos porque el validador rechazó el nombre del campo, no porque se demostrara que maneja bien las contradicciones.

Con este modelo, zero-shot fue más útil para preparar el JSON, por eso el chatbot la usa por defecto. El control de contradicciones se agregó en el código. La comparación se hizo una vez, con dos notas y temperatura 0, así que no se puede generalizar. Los datos están en `evidencias/ia_comparacion.json`.

## 7. Prueba de componentes

Se probaron el servicio, n8n, la IA y el bot que se usarán en la exposición. **Esta prueba no es el KPI, no usa la voz de una persona y no incluye una aprobación.**

| Prueba | Resultado |
|---|---|
| Servicio, formulario de n8n, API de chat y API de audio (4 comprobaciones) | Los 4 respondieron con HTTP 200 |
| Bot con RACK-01 | LAB-02 / Soporte de infraestructura |
| Transcripción de la voz sintética | «El rack 01 llegó a 31,2 grados.» |
| Cadena de IA con esa transcripción | JSON válido, prioridad media y acción sugerida |
| Nota sobre RACK-02 | Rechazada antes de llamar a la IA de texto |
| Ticket de INC-004 sin aprobación | Rechazado con el código 409 |
| Registros antes y después | Sin cambios: 10 lecturas, 5 incidentes y 20 eventos |

### Flujo completo en Google Chrome

Un script controló Chrome y guardó 21 capturas. Usó IA local real y voz sintética. **Las decisiones se registraron como «Prueba automatizada (script)»: no son aprobaciones humanas. La prueba no es el KPI y no completa P02.**

| Prueba | Resultado |
|---|---|
| N01 y N02: 27,0 y 30,0 °C | Lecturas guardadas, sin incidentes |
| N03: 31,2 °C | Se abrió INC-006 |
| N04 y N05: catálogo | Se mostró la ficha de RACK-01. RACK-99 no tiene ficha |
| N06: bot | Ficha correcta en INC-006 |
| N07: nota sobre RACK-02 | Rechazada, sin cambiar el incidente |
| N08: audio | Transcripción, JSON y propuesta correctos |
| N09: ticket sin aprobación | Rechazado con el código 409 |
| N10: aprobación en n8n | TCK-001 con los mismos ID |
| N11: rechazo en n8n | INC-007 quedó RECHAZADO, sin ticket |
| N12 y N13: RACK-99 | INC-008 quedó EN_REVISION. El bot y el agente registraron excepciones |
| N14: filtro del tablero | Solo lecturas de RACK-99 |
| N15: INC-001 a INC-005 | Sin cambios |

Las capturas y los detalles están en `evidencias/navegador/`.

## 8. Matriz de pruebas funcionales

Salvo que se indique otra carpeta, las evidencias están en `evidencias/`.

| ID | Entrada | Resultado esperado | Resultado obtenido | Estado | Evidencia |
|---|---|---|---|---|---|
| P01 | RACK-01, 27,0 °C | Guardar la lectura, sin incidente | Se guardó. Había 2 incidentes antes y después | Correcta | `p01_lectura_normal.json` |
| P02 | RACK-01, 31,2 °C | INC-001, ficha, JSON, aprobación y ticket | INC-001, ficha y JSON correctos. Aprobado en n8n. TCK-002 tiene los mismos ID | Correcta, con voz sintética | `p02/README.md`, `p02/aprobacion_y_ticket.json` |
| P03 | RACK-99 | Excepción y revisión, sin usar otra ficha | INC-002 quedó EN_REVISION, sin ficha ni ticket | Correcta | `rpa/INC-002_RACK-99.json` |
| P04 | Ticket de INC-001 sin aprobación | Rechazarlo | Código 409, sin ticket | Correcta | `ticket_sin_aprobacion.txt` |
| P05 | Regla cambiada a `>=` | Detener el pipeline | Fallaron 2 de 25 pruebas. No se construyó la imagen | Correcta | `pipeline/github_actions.txt` |
| P06 | Umbral de 80 °C en la IaC | Rechazarlo | OpenTofu terminó con código 1 | Correcta | `iac/validacion_opentofu.txt` |
| P07 | Reinicio del servicio | Conservar los datos | 7 lecturas antes y 7 después | Correcta | `docker/compose_en_ejecucion.txt` |
| P08 | Nota sobre RACK-02 para RACK-01 | Rechazarla | Rechazada antes de llamar a la IA de texto | Correcta | `ia_cadena_local.json` |
| P09 | Agente real con INC-999 | Consulta y excepción, sin ticket | 2 consultas y 1 excepción en la prueba final | Correcta después de corregir el flujo | `n8n/prueba_modelo_local.md` |
| P10 | Agente que no usa su herramienta | Detener el flujo | Sin consultas ni eventos nuevos | Correcta | `n8n/prueba_modelo_local.md` |
| P11 | Nota o resumen con RAG-01 | Rechazarlo | Falló en INC-003. Las pruebas pasan con el nuevo control | Corregida | `p02/README.md` |
| P12 | 3 casos en una copia aislada, con decisión de un script | Ticket con los mismos ID | 3 de 3 tickets con los ID correctos | Correcta solo como prueba técnica | `prueba_tecnica_aislada/README.md` |
| P13 | Servicio, n8n, bot, audio, IA y controles | Todo responde y no cambian los registros | 10 de 10 comprobaciones correctas | Correcta, con voz sintética | `prueba_componentes.json` |
| P14 | Flujo completo en Chrome, con decisiones de un script | Ticket, rechazo y excepción, con los ID correctos | 15 de 15 comprobaciones correctas. INC-001 a INC-005 no cambiaron | Correcta solo como prueba técnica | `navegador/README.md` |

**P12 y P14 no son aprobaciones humanas ni reemplazan P02.** En P12, el tiempo técnico promedio fue de 19,7 s (20,5; 18,3 y 20,2 s). No incluye el tiempo que tarda una persona en revisar y decidir, así que **no es el KPI**.

## 9. Incidentes registrados

| ID | Origen | Estado a las 20:30 del 1 de diciembre | Ticket |
|---|---|---|---|
| INC-001 | P02, aprobado a nombre de Sebastian | `TICKET_CREADO` | TCK-002 |
| INC-002 | P03, con RACK-99 | `EN_REVISION` | No |
| INC-003 | Ensayo con el error RAG-01 | `EN_REVISION` | No |
| INC-004 | Ensayo después de la corrección. Aprobado en el chatbot durante el video | `TICKET_CREADO` | TCK-003 |
| INC-005 | Prueba del asistente, sin abrir n8n | `PROPUESTO` | No |
| INC-006 | Prueba en Chrome, aprobado por un script | `TICKET_CREADO` | TCK-001 |
| INC-007 | Prueba en Chrome, rechazado por un script | `RECHAZADO` | No |
| INC-008 | Prueba en Chrome, con RACK-99 | `EN_REVISION` | No |
| INC-009 | Video: 30,1 °C. n8n registró una excepción porque no tenía ficha | `EN_REVISION` | No |

**Ninguno de estos incidentes sirve para el KPI.** Los datos completos están en `evidencias/estado_actual.json`. También hay 4 excepciones de INC-999, un ID que no existe y se usó para probar el agente. Dos son de intentos no válidos. Se conservaron y se explican en `evidencias/n8n/prueba_modelo_local.md`.

## 10. Errores encontrados

| Error | Cómo se detectó | Qué se hizo | Comprobación |
|---|---|---|---|
| Zero-shot aceptaba notas sobre otro rack | Comparación de prompts | Se agregó un control antes de llamar a la IA | 5 casos automáticos y P08 |
| Few-shot cambiaba el nombre de un campo | Validación del JSON | Se eligió zero-shot por defecto. **No se corrigió few-shot** | Cadena de IA de la sección 7, con zero-shot |
| Whisper escribió RAG-01 y la IA lo repitió | Ensayo INC-003 | Se agregó vocabulario para Whisper y un control de códigos en la nota y el resumen | 3 casos automáticos y ensayo INC-004 |
| El agente respondió sin consultar | Prueba con el modelo real | Se acortaron las instrucciones y se agregó un control en n8n. Al probar solo las instrucciones, pidió la herramienta en 5 de 5 casos, frente a 0 de 5 antes | P09 y P10 |
| La IA local aparecía como «unhealthy» | Estado de Docker | Se corrigió el puerto de la comprobación | El contenedor aparece como `healthy` |
| El bot no cargaba una biblioteca | Prueba en una ruta muy larga de Windows | El proyecto se movió a una ruta corta | Consulta del bot de la sección 7 |

## 11. KPI

**Reducción (%) = (promedio manual − promedio automatizado) ÷ promedio manual × 100**

| Modalidad | Caso 1 | Caso 2 | Caso 3 | Promedio |
|---|---|---|---|---|
| Manual | Sin medir | Sin medir | Sin medir | No se puede calcular |
| Automatizada | Sin medir | Sin medir | Sin medir | No se puede calcular |

La herramienta de medición está lista y no calcula el KPI si faltan datos. **Todavía no se puede afirmar que la solución reduce el tiempo.** El 33,3 % de la guía es un ejemplo, no un resultado de este proyecto.

## 12. Qué falta comprobar

- El KPI, con tres casos manuales y tres automatizados.
- El micrófono con una voz real.
- La demostración completa en 4 minutos.
- El asistente de medición con una persona que decida.
- El prototipo con un sensor real, varios usuarios o una carga alta.

## 13. Evidencia de cada requisito

| Requisito | Archivos o evidencias | Estado |
|---|---|---|
| Repositorio, README y variables de ejemplo | `README.md`, `.env.example` | Hecho |
| Contenedores | `Dockerfile`, `compose.yml`, `compose.ia.yml`, `evidencias/docker/` | Hecho |
| Pipeline correcto y bloqueado | `.github/workflows/ci.yml`, `evidencias/pipeline/` | Hecho |
| IaC y tarea repetible | `infra/main.tf`, `scripts/desplegar_simulado.py`, `evidencias/iac/` | Hecho |
| Prompts, comparación y cadena | `ia/`, `evidencias/ia_comparacion.json`, `evidencias/ia_cadena_local.json` | Hecho |
| Chatbot, audio y JSON | `chatbot/app.py`, `evidencias/p02/`, `evidencias/chatbot_interacciones.jsonl` | Hecho con voz sintética |
| Registro y tablero de lecturas | `servicio/`, `iot/simulador.py`, `evidencias/iot_cinco_lecturas.txt`, `evidencias/tablero.png` | Hecho |
| Bot, exportación y excepciones | `rpa/bot.py`, `evidencias/rpa/` | Hecho |
| Agente, consulta y excepción | `agente/flujo_n8n.json`, `evidencias/n8n/` | Hecho |
| Aprobación humana y ticket | `evidencias/p02/aprobacion_y_ticket.json`, `evidencias/p02/3_tablero_aprobacion_y_ticket.png` | Hecho con INC-001 y TCK-002. Sin inicio de sesión que compruebe la identidad |
| Mismos ID en el flujo | `test_flujo_completo_mantiene_los_ids`, `evidencias/p02/`, `evidencias/prueba_tecnica_aislada/`, `evidencias/navegador/` | Hecho: coinciden en INC-001, desde la lectura hasta TCK-002 |
| KPI | `kpi/medir.py` | **Sin medir** |
| Video de respaldo | `evidencias/video/README.md` y enlace en el informe | Entregado. Dura 7:29 |
| Aportes de los integrantes | Sección 7.2 del informe | Incluido: un solo integrante |
