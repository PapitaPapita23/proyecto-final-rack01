# Prueba completa en Google Chrome

1 de diciembre de 2026, de 17:55:12 a 17:57:10. Google Chrome 158, servicio y n8n en Docker, e IA local real.

**Resultado: 15 de 15 comprobaciones correctas.** n8n funcionó en el primer intento en los tres casos.

## Aclaraciones

- **Un script controló Chrome y registró las dos decisiones** como «Prueba automatizada (script)». No son aprobaciones humanas.
- **Esta prueba no es el KPI y no completa P02.** Durante esta prueba, INC-001 todavía no tenía una decisión. Una persona lo aprobó después (`../p02/README.md`).
- El audio es una **voz sintética**. No se probó el micrófono.
- El script creó INC-006, INC-007 e INC-008. INC-001 a INC-005 no cambiaron.
- TCK-001 pertenece a INC-006. El ticket de INC-001 es TCK-002.

## Resultados

| ID | Prueba | Resultado | Capturas |
|---|---|---|---|
| N01 | 27,0 °C | Lectura guardada, sin incidente | `01_lectura_normal.png` |
| N02 | 30,0 °C | Lectura guardada, sin incidente | `02_limite_30.png` |
| N03 | 31,2 °C | Se abrió INC-006 | `03_alerta.png` |
| N04 | RACK-01 en el catálogo | Se mostró su ficha | `04_catalogo_rack01.png` |
| N05 | RACK-99 en el catálogo | Se avisó que no hay ficha | `05_catalogo_rack99.png` |
| N06 | Bot con INC-006 | LAB-02 / Soporte de infraestructura | `06_ficha_del_bot.png` |
| N07 | Nota sobre RACK-02 en el chatbot | Rechazada, sin cambiar el incidente | `07_nota_rechazada.png` |
| N08 | Audio en el chatbot | Transcripción y JSON correctos; propuesta enviada | `08_audio_y_json.png`, `09_propuesta_enviada.png` |
| N09 | Ticket sin aprobación | Rechazado con el código 409 | `10_sin_aprobacion_sin_ticket.png` |
| N10 | INC-006 en n8n; el script aprueba | TCK-001 con los mismos ID | `11_n8n_formulario.png`, `decision_aprobar.png`, `12_n8n_ticket_decision_de_script.png`, `13_tablero_ticket.png` |
| N11 | Nota escrita e INC-007 en n8n; el script rechaza | RECHAZADO, sin ticket. Al pedirlo después, el servicio respondió 409 | `14_nota_escrita_y_json.png`, `decision_rechazar.png`, `15_n8n_rechazo_decision_de_script.png`, `16_tablero_rechazo.png` |
| N12 | Bot con RACK-99 (INC-008) | EN_REVISION, sin ficha | `17_excepcion_rack99.png` |
| N13 | INC-008 en n8n | Excepción del agente, sin ticket | `18_n8n_excepcion.png` |
| N14 | Filtro del tablero | Solo lecturas de RACK-99 | `19_filtro_rack99.png` |
| N15 | INC-001 a INC-005 | Sin cambios | Comparación en `resultados.json` |

Las lecturas se enviaron con el sensor simulado. El pedido de ticket de N09 y el pedido final de N11 se hicieron directamente a la API. Las demás acciones se hicieron en Chrome, y los resultados también se compararon con los datos del servicio.

- `resultados.json`: resultado esperado, resultado obtenido y tiempo de cada prueba. Los tiempos incluyen pausas y capturas, así que **no sirven para el KPI**.
- `rpa/`: resultados del bot en JSON y CSV, capturas y registro.
- En N08, `resultados.json` dice «face» antes de la nota. Es el nombre de un ícono de Streamlit y no forma parte de la transcripción (`08_audio_y_json.png`). El script ya se corrigió.
- Después de la prueba, se agregó «decision_de_script» al nombre de dos capturas para evitar confusiones. Las imágenes no cambiaron.

## Cómo repetirla

Los contenedores deben estar encendidos y ya deben existir INC-001 a INC-005, porque el script comprueba que no cambien. Antes, mueva los resultados anteriores a otra carpeta. **Cada ejecución crea tres incidentes nuevos y puede crear un ticket.**

```powershell
.\.venv\Scripts\python scripts/prueba_navegador.py
```
