# Prueba técnica hasta el ticket, en una copia aislada

**Esto no es el KPI, P02 ni una aprobación humana.** Un script tomó la decisión a nombre de «Prueba automática».

1 de diciembre de 2026, con IA local real y una voz sintética. Se usó una copia temporal del servicio y de n8n, en otros puertos y con una base de incidentes vacía. Por eso **sus INC-001, INC-002 e INC-003 no son los incidentes reales con esos ID**. La copia se borró al terminar. El INC-001 real y las mediciones del KPI no cambiaron.

Se usó `scripts/caso_automatizado.py`, con dos cambios para la copia: la dirección de n8n y un script que enviaba el formulario en lugar de una persona.

| Caso de la copia | Ticket | Tiempo técnico |
|---|---|---|
| INC-001 | TCK-001 | 20,5 s |
| INC-002 | TCK-002 | 18,3 s |
| INC-003 | TCK-003 | 20,2 s |
| **Promedio** | | **19,7 s** |

## Qué se comprobó

- En los 3 casos, el equipo coincidió en la lectura, la ficha, la propuesta y el ticket. También coincidieron los ID del incidente y de la lectura.
- El servicio recibió dos consultas por incidente (la del agente y la comprobación fija), una decisión y un pedido de ticket.
- El asistente esperó el ticket y guardó el tiempo.

Los registros están en `registros.json` y los tiempos, en `tiempos_tecnicos.json`.

## Qué no demuestra

- No demuestra que una persona revisó o aprobó los casos. Como el servicio no tiene inicio de sesión, un script pudo enviar la decisión. Es una limitación conocida; la mejora prioritaria es agregar inicio de sesión y permisos.
- No permite calcular la reducción del KPI. Falta el tiempo que tarda una persona en revisar y decidir, y también las mediciones manuales.
