# Prueba técnica del flujo de n8n con un modelo simulado

**No demuestra el uso de IA real ni una aprobación humana.** Es una prueba técnica de las conexiones, hecha el 1 de diciembre de 2026 en n8n 2.50.5, en local y sin Docker:

- Un programa local reemplazó al modelo: pidió usar `consultar_incidente` y respondió con un texto fijo.
- La ficha y la propuesta eran datos fijos. Un navegador automatizado llenó el formulario como «Prueba automática».
- Se usó una copia del flujo. Solo cambiaron la URL del servicio y la credencial, que era ficticia.
- La base era temporal, así que estos INC-001 y TCK-001 **no son los de la demostración**.

## Resultado

```text
APROBAR INC-001 -> Ticket TCK-001 creado | INC-001 · RACK-01 · Soporte de infraestructura | Form automated with 
RECHAZAR INC-002 -> Propuesta rechazada | La decisión quedó registrada y no se creó ningún ticket. | Form automated with 
INEXISTENTE INC-999 -> Excepción registrada | No se creó ningún ticket. El caso requiere revisión. | Form automated with 
YA CERRADO INC-001 -> Sin cambios | El incidente ya está cerrado (TICKET_CREADO) | Form automated with 
INC-001 TICKET_CREADO TCK-001
INC-002 RECHAZADO None
INC-001 INCIDENTE_ABIERTO LEC-20261201-115156-319856: 31.2 °C supera 30.0 °C
INC-001 FICHA_RPA LAB-02 / Soporte de infraestructura
INC-001 PROPUESTA_IA Propuesta fija de prueba (no es IA).
INC-001 APROBADO Decisión de Prueba automática
INC-001 TICKET_CREADO TCK-001
INC-002 INCIDENTE_ABIERTO LEC-20261201-115202-230364: 31.2 °C supera 30.0 °C
INC-002 FICHA_RPA LAB-02 / Soporte de infraestructura
INC-002 PROPUESTA_IA Propuesta fija de prueba (no es IA).
INC-002 RECHAZADO Decisión de Prueba automática
INC-999 EXCEPCION [agente] No está listo para aprobar: No existe el incidente INC-999
```

## Llamadas que recibió el modelo simulado

```text
PEDIDO /v1/chat/completions herramientas= ['consultar_incidente'] resultados= []
PEDIDO /v1/chat/completions herramientas= ['consultar_incidente'] resultados= ['[{"incidente_id":"INC-001","lectura_id":"LEC-20261201-115156-319856","equipo_id":"RACK-01","temperatura_c":31.2,"detectado_en":"2026-12-01T11:51:56.70']
PEDIDO /v1/chat/completions herramientas= ['consultar_incidente'] resultados= []
PEDIDO /v1/chat/completions herramientas= ['consultar_incidente'] resultados= ['[{"incidente_id":"INC-002","lectura_id":"LEC-20261201-115202-230364","equipo_id":"RACK-01","temperatura_c":31.2,"detectado_en":"2026-12-01T11:52:02.53']
PEDIDO /v1/chat/completions herramientas= ['consultar_incidente'] resultados= []
PEDIDO /v1/chat/completions herramientas= ['consultar_incidente'] resultados= ['[{"detail":"No existe el incidente INC-999"}]']
PEDIDO /v1/chat/completions herramientas= ['consultar_incidente'] resultados= []
PEDIDO /v1/chat/completions herramientas= ['consultar_incidente'] resultados= ['[{"incidente_id":"INC-001","lectura_id":"LEC-20261201-115156-319856","equipo_id":"RACK-01","temperatura_c":31.2,"detectado_en":"2026-12-01T11:51:56.70']
```
