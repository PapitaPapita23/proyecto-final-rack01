# Prueba del agente de n8n con un modelo local real

1 de diciembre de 2026. n8n 2.50.5, llama.cpp y Qwen2.5 1.5B Instruct (Q4_K_M), en contenedores y sin clave de API. Un navegador automatizado llenó el formulario.

**Esta prueba no incluye una aprobación humana ni crea un ticket.** Se usó INC-999, que no existe, para probar la excepción. INC-001 no cambió.

## 1. Problema encontrado

Con las primeras instrucciones, el agente respondió que INC-999 no existía **sin usar la herramienta**. El servicio recibió una sola consulta, la comprobación fija del flujo. El flujo registró bien la excepción, pero la respuesta del agente no se basaba en datos.

## 2. Instrucciones

Se enviaron al modelo las dos versiones con cinco ID (INC-001, 003, 007, 010 y 999) y temperatura 0. Solo se miró si pedía la herramienta; no se consultó ni cambió ningún incidente.

| Instrucciones | Pidió la herramienta |
|---|---|
| Primera versión, más larga | 0 de 5 |
| Versión final, más corta | 5 de 5 |

Son pocas pruebas y los textos son parecidos. Esto no garantiza que el modelo use la herramienta siempre, así que el flujo también lo comprueba.

## 3. Control en el flujo

El nodo **¿Consultó el incidente?** revisa si el agente usó la herramienta. Si no la usó, el flujo se detiene sin cambiar el incidente.

| Prueba | Consultas de INC-999 | Eventos de INC-999 | Resultado |
|---|---|---|---|
| Primeras instrucciones + control | 0 | De 3 a 3 | «Sin cambios: el agente no consultó» |
| Versión final | 2: la del agente y la fija | De 3 a 4 | «Excepción registrada» (`excepcion_modelo_local.png`) |

## Por qué hay cuatro eventos de INC-999

- El primero es de la prueba que mostró el problema.
- El segundo y el tercero son de dos intentos no válidos: falló la copia del archivo y n8n siguió usando el flujo anterior.
- El cuarto es de la versión final.

No se borró ninguno, para conservar el historial completo.
