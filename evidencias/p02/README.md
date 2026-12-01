# P02: INC-001, desde la lectura hasta el ticket

1 de diciembre de 2026. Servicio en Docker e IA local real: Qwen2.5 1.5B para el chat y Whisper small para el audio.

| Paso | Resultado | Evidencia |
|---|---|---|
| Lectura | RACK-01, 31,2 °C, `LEC-20261201-121955-026156` | `../iot_cinco_lecturas.txt` |
| Incidente | INC-001 | `../registro_incidentes.json` (registro anterior a la propuesta) |
| Ficha del bot | LAB-02 / Soporte de infraestructura | `../rpa/INC-001_RACK-01.json` |
| Transcripción | «El rack 01 llegó a 31,2 grados.» | `1_chatbot_transcripcion_y_json.png`, `../chatbot_interacciones.jsonl` |
| JSON validado | El equipo, la temperatura y la cola coinciden con la lectura y la ficha | `1_chatbot_transcripcion_y_json.png` |
| Propuesta enviada | Estado PROPUESTO | `2_chatbot_propuesta_enviada.png` |
| Consulta del agente | Usó `consultar_incidente` una vez. Después, el flujo comprobó el estado | `aprobacion_y_ticket.json` (ejecución 11 de n8n) |
| **Aprobación** | **18:19:57: «APROBADO. Decisión de Sebastian»** | `aprobacion_y_ticket.json`, `3_tablero_aprobacion_y_ticket.png` |
| **Ticket** | **18:19:58: TCK-002. El equipo, la lectura y el incidente coinciden** | `aprobacion_y_ticket.json`, `3_tablero_aprobacion_y_ticket.png` |

## Aclaraciones

- **El audio es una voz sintética de Windows** (`../audio/nota_voz_sintetica.wav`). No es la voz de ningún integrante. La transcripción sí la hizo Whisper.
- Un navegador automatizado usó el chatbot: subió el audio y envió la propuesta. **No registró ninguna decisión.**
- **La decisión la tomó después una persona en el formulario de n8n.** El servicio no tiene inicio de sesión, así que el nombre registrado no demuestra su identidad.
- La captura `3_tablero_aprobacion_y_ticket.png` se tomó de forma automática **después** de la aprobación. No hay una captura del formulario de INC-001 en el momento de la decisión.
- **Este caso no sirve para el KPI:** pasaron unas 6 horas entre la lectura y la decisión.
- TCK-001 es de INC-006, aprobado por un script en otra prueba (`../navegador/README.md`).

## Ensayos anteriores

| Incidente | Qué pasó | Estado en ese momento |
|---|---|---|
| INC-003 | Whisper escribió «RAG-01» en lugar de «rack 01». El resumen de la IA repitió el error y el control no lo detectó. El agente consultó el incidente y n8n mostró el formulario. No se registró ninguna decisión. | EN_REVISION, con el motivo registrado |
| INC-004 | Se repitió el ensayo después de corregir el error. La transcripción y el resumen fueron correctos. | PROPUESTO |
| INC-005 | Prueba de `scripts/caso_automatizado.py --sin-navegador`. No cuenta para el KPI. | PROPUESTO |

Después de INC-003 se hicieron dos cambios:

1. Whisper recibe el vocabulario del caso, **sin el número del rack ni la temperatura**. Con el mismo audio, transcribió bien las tres veces.
2. El código rechaza códigos desconocidos, como `RAG-01`, en la nota **y en el resumen de la IA**. Hay pruebas para los dos casos.
