# Los avisos por WhatsApp salen de una bandeja de salida en PostgreSQL y se resuelven con el botón

Coordinación necesita enterarse de una **Incidencia** sin tener Kotoduo abierto, y poder marcarla resuelta
desde el teléfono. Los avisos se envían por WhatsApp con la Cloud API de Meta, usando plantillas de categoría
Utilidad. La plantilla de incidencia lleva un botón de respuesta rápida, «Marcar resuelta».

Decisiones:

- **Bandeja de salida en la base.** Los triggers de `historial_etapas` y `disenos`, junto con `encolar_atrasadas()`,
  escriben en `notificaciones` dentro de la misma transacción que produce el evento. Un despachador (tarea asyncio
  en la API) envía y reintenta. Si Meta no responde, no se pierde el aviso ni falla la acción del operario.
- **Destinatarios por capacidad.** `eventos_notificacion` relaciona cada evento con una **Capacidad**
  (ADR 0001). Solo reciben avisos las personas activas que registraron su número y aceptaron.
- **Un token por aviso en el botón.** El payload del botón es un token aleatorio de esa notificación. Al
  presionarlo, la base comprueba que el número que responde sea el del destinatario y que esa persona conserve la
  capacidad `resolver_incidencias`.
- **El comentario es obligatorio.** El botón no resuelve de inmediato: deja un pendiente de 30 minutos en
  `whatsapp_pendientes` y pide el comentario. El siguiente texto de ese número resuelve la incidencia por medio de
  `resolver_incidencia()`, la misma función que usa la app. Todos los textos de respuesta salen de SQL.
- **Webhook firmado.** Solo se acepta el cuerpo con `X-Hub-Signature-256` válido (HMAC-SHA256 con el App Secret).
  Los reenvíos de Meta se descartan con `whatsapp_recibidos`.

## Considered Options

- **Enviar desde el endpoint, sin bandeja:** es más simple, pero un corte de Meta haría fallar la detención o
  perdería el aviso. Se descartó.
- **Resolver con el botón, sin comentario:** era lo más rápido para coordinación, pero el operario no sabría
  qué se hizo. El usuario pidió el comentario.
- **Un SDK de WhatsApp:** los oficiales son de Node o están archivados. La API son dos llamadas HTTP; se usa la
  biblioteca estándar para no sumar dependencias.

## Consequences

- Sin datos de Meta, la app funciona con `WHATSAPP_PROVEEDOR=simulado`. El simulador (`#/whatsapp-simulador`)
  firma y pasa por el mismo manejador que el webhook real, así que las pruebas y la demo ejercitan el mismo
  código.
- El teléfono es un dato personal. Su uso es voluntario y con consentimiento, se borra al retirarlo y los avisos
  se purgan a los 90 días. Meta actúa como encargado del tratamiento (aviso de privacidad).
- Las plantillas viven en dos lugares: en Meta (la versión aprobada) y en `app/whatsapp.py` (la que usa el
  simulador). Si se cambia el texto, hay que actualizar ambos y volver a pedir la aprobación.
