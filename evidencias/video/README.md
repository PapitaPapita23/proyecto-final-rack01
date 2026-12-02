# Video de respaldo

`Final_Mija_Sebastian.mp4`: 1 de diciembre de 2026, de 19:51 a 19:59. Dura **7:29**, con audio y en 1920 × 1080. Se grabó con Zoom.

**El video está en Google Drive, no en el repositorio.** El enlace aparece en el informe y en el `LEEME.txt` del ZIP.

**Dura más que el máximo de 4 minutos de la guía.** Los primeros 3:37 corresponden a la presentación; la demostración va de 3:38 a 7:29.

## Índice

| Minuto | Qué se ve | Registro del servicio |
|---|---|---|
| 0:00 a 3:37 | Presentación: problema, KPI, arquitectura y función de cada unidad | — |
| 3:38 | Tablero con el historial | — |
| 3:46 | P01: PowerShell envía 27,0 °C | `LEC-20261201-195530-738585`, sin alerta |
| 4:02 | El tablero muestra la lectura como Normal, sin incidente | — |
| 4:38 | PowerShell envía **30,1 °C**, que supera el umbral | 19:56:22, INC-009 abierto |
| 4:48 | El tablero muestra ALERTA e INC-009 | — |
| 4:55 aprox. | Formulario de n8n con INC-009 | — |
| 5:15 | n8n muestra «Excepción registrada». INC-009 todavía no tenía ficha ni propuesta | 19:56:49, excepción del agente; INC-009 pasa a EN_REVISION |
| 5:21 | Enlace «← Volver al inicio» | — |
| 5:24 | Chatbot. Se elige **INC-004**, un ensayo de las 13:37 que ya tenía ficha y propuesta, hecho con voz sintética | — |
| 6:15 aprox. | Decisión «aprobar» **en el chatbot**, no en n8n | 19:58:01, «Decisión de Sebastian» |
| 6:33 aprox. | El chatbot muestra «Ticket TCK-003 creado» | 19:58:11, TCK-003 |
| 6:38 a 7:29 | El tablero muestra TCK-003 y los eventos. La lectura y el incidente coinciden | INC-004 y `LEC-20261201-133749-013432` |

Las imágenes `1_*` a `4_*` se tomaron del video a las 5:10, 6:30, 6:36 y 7:12.

## Qué no muestra el video

- La búsqueda del bot ni la excepción de RACK-99 (P03). Esas pruebas están en `../rpa/` y `../navegador/`.
- El micrófono, la transcripción ni la propuesta de la IA hecha en vivo.
- La aprobación en n8n. La de INC-001 está en `../p02/`.
- Las ejecuciones de GitHub Actions.

## Aclaraciones

- Con la traducción automática de Chrome activada, el encabezado del chatbot muestra **30,1 °C** para INC-004. El servicio y el JSON de esa misma pantalla registran **31,2 °C**. La traducción también cambió algunos textos de los botones.
- El servicio no tiene inicio de sesión, así que el nombre del aprobador no demuestra su identidad.
- TCK-003 no sirve para el KPI: la lectura de INC-004 era de las 13:37 y se aprobó a las 19:58.
