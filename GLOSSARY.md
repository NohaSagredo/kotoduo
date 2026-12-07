# Kotoduo · control de producción del taller

Lenguaje del taller gráfico que usa Kotoduo para seguir cada trabajo desde la venta hasta la entrega.

## Trabajo y producción

**Orden de trabajo**:
Un encargo de un cliente que el taller produce y entrega; se identifica con un código como OT-2026-0101.
_Evitar_: pedido, trabajo (como sustantivo técnico), OT suelta en textos largos

**Etapa**:
Uno de los pasos de la ruta de una **Orden de trabajo**, hecho en un **Área** del taller y a cargo de un responsable.
_Evitar_: tarea, paso

**Etapa disponible**:
Una **Etapa** a la que ya le toca según la ruta: no tiene **Espera**. Aun así puede tener un **Bloqueo**.
_Evitar_: etapa actual

**Bloqueo**:
Lo que impide iniciar una **Etapa disponible**: el diseño de la **Orden de trabajo** sin aprobar o materiales faltantes. Le toca, pero falta algo.
_Evitar_: impedimento, traba

**Espera**:
Lo que hace que una **Etapa** todavía no sea disponible: hay etapas anteriores sin completar o, con **Traspaso parcial**, la anterior aún no entrega unidades. Todavía no le toca.
_Evitar_: bloqueo (para este caso)

**Traspaso parcial**:
Forma de encadenar dos **Etapas** en que la siguiente puede empezar en cuanto la anterior entrega unidades buenas, sin esperar a que termine.

**Detención**:
La pausa, con tipo y motivo, de una **Etapa** que ya estaba en proceso. No es un **Bloqueo**: la etapa ya había empezado.
_Evitar_: pausa (en textos para personas), problema

**Incidencia**:
Lo que abre cada **Detención**: el problema reportado por el operario, que coordinación marca resuelta con un comentario de cómo se resolvió. Resolverla no reanuda la **Etapa**; reanudar la etapa sí cierra la incidencia que siga abierta.
_Evitar_: ticket, reclamo

**Aviso por WhatsApp**:
Mensaje que Kotoduo envía al teléfono de una persona que dio su consentimiento, cuando ocurre un evento de su **Rol** (incidencia, diseño por revisar, orden atrasada, orden lista).
_Evitar_: notificación push (es otra cosa: la del navegador)

**Área**:
Una sección del taller con su equipo (impresión, sublimación, confección…); cada **Etapa** se hace en una.
_Evitar_: departamento, sección

**Merma**:
Unidades perdidas al producir una **Etapa**; siempre lleva una explicación.

## Personas y permisos

**Rol**:
El perfil de una persona en el taller: ventas, diseño, coordinación, operación o administración.
_Evitar_: perfil (en el modelo), tipo de usuario

**Capacidad**:
Algo que una persona puede hacer. Las de su **Rol** valen en todo el sistema (crear órdenes); las de un recurso valen para una **Orden de trabajo** o **Etapa** concreta (iniciar esta etapa).
_Evitar_: permiso suelto, acceso
