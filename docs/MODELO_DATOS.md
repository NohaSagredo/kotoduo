# Modelo de datos

PostgreSQL 16, esquema `kotoduo`. Evoluciona el modelo original (migración 001) sin reescribirlo: cada cambio es una migración nueva.

## Diagrama entidad-relación

```mermaid
erDiagram
    roles ||--o{ usuarios : "tiene"
    areas ||--o{ usuarios : "área habitual"
    usuarios ||--o{ ordenes_trabajo : "crea"
    tipos_trabajo ||--o{ ordenes_trabajo : "clasifica"
    tipos_trabajo ||--o{ plantilla_etapas : "ruta modelo"
    areas ||--o{ plantilla_etapas : ""
    ordenes_trabajo ||--|{ lineas_orden : "productos"
    ordenes_trabajo ||--o{ etapas_orden : "ruta"
    areas ||--o{ etapas_orden : "responsable"
    usuarios ||--o{ etapas_orden : "asignado"
    etapas_orden ||--o{ historial_etapas : "cambios de estado"
    usuarios ||--o{ historial_etapas : "actor"
    ordenes_trabajo ||--o{ disenos : "versiones"
    usuarios ||--o{ disenos : "registra / revisa"
    usuarios ||--o{ sesiones : ""
    usuarios ||--o{ auditoria : "actor"
    etapas_orden ||--o{ registros_produccion : "avance"
    usuarios ||--o{ registros_produccion : "registra"
    disenos ||--o{ archivos_diseno : "imagen / PDF"
    ordenes_trabajo ||--o{ notas_orden : "notas"
    ordenes_trabajo ||--o{ materiales_orden : "materiales"
    etapas_orden |o--o{ materiales_orden : "necesarios para"
    historial_etapas ||--o| incidencias : "detención abre"
    usuarios ||--o{ incidencias : "resuelve"
    eventos_notificacion ||--o{ notificaciones : "plantilla"
    usuarios ||--o{ notificaciones : "destinatario"
    notificaciones ||--o| whatsapp_pendientes : "espera comentario"
```

## Tablas

| Tabla | Propósito | Reglas principales |
|---|---|---|
| `roles` | Perfiles: administración, coordinación, ventas, diseño, operación. | Código restringido por CHECK. |
| `capacidades` | Lo que alguien puede hacer en el sistema (crear órdenes, planificar, operar etapas…). | Código en minúsculas. Migración 010. |
| `capacidades_rol` | Matriz rol × capacidad: la **única** fuente de los permisos por perfil. La leen las funciones (`tiene_capacidad`), la API (`requiere()`) y la sesión. | `(rol, capacidad)` único. Solo se cambia con una migración (ADR 0001). |
| `usuarios` | Cuentas. | Identificador único sin distinguir mayúsculas (índice sobre `lower(btrim())`), formato `[A-Za-z0-9._-]`, hash Argon2id, `activo`, área habitual opcional. |
| `areas` | Áreas productivas (Bordado, Sublimación…). | Código y nombre únicos; se desactivan, no se borran. |
| `tipos_trabajo` | Familias de trabajo con su ruta modelo y si requieren diseño. | Código en mayúsculas. |
| `plantilla_etapas` | Pasos de la ruta modelo por tipo. | `(tipo, posicion)` único. |
| `ordenes_trabajo` | Trabajo solicitado. | Código único sin distinguir mayúsculas ni espacios; `cliente` = organización, **sin datos de contacto ni montos**; `requiere_diseno`; `prioridad` normal/urgente; `cierre` entregada/anulada con fecha, autor y motivo (obligatorio al anular). Cerrada = inmutable (trigger). |
| `lineas_orden` | Productos de la orden. | Cantidad 1–100.000; `especificaciones` JSONB que debe ser objeto (talla, color, medidas, insumos), máximo 4 KB. Se agregan, editan o quitan solo mientras ninguna etapa haya comenzado (trigger). |
| `etapas_orden` | Ruta propia de cada orden. | `(orden, posicion)` único; estado ∈ pendiente/en_proceso/pausada/completada; una etapa iniciada no cambia de actividad, área, posición ni forma de avance, y solo se eliminan pendientes (trigger). `en_paralelo` (empieza junto con la anterior) y `traspaso_parcial` (empieza con las unidades buenas que entrega la anterior) son excluyentes. |
| `historial_etapas` | Cada cambio de estado: quién, cuándo, de qué a qué y por qué. | Pausa exige motivo y se clasifica (`categoria`: insumos, máquina, diseño, personal, calidad, otro); **solo inserción** (trigger y privilegios). |
| `registros_produccion` | Unidades buenas y merma registradas en una etapa. | Solo en etapas en proceso y por su responsable; la merma exige explicación; las buenas acumuladas no superan el total de la orden; **solo inserción**. |
| `disenos` | Versiones de diseño por orden. | `(orden, version)` único; revisado ⇔ tiene revisor y fecha; rechazo exige observaciones. |
| `archivos_diseno` | Imagen (PNG, JPEG, WebP) o PDF de una versión. | Hasta 5 MB y 4 por versión; SHA-256 calculado por la BD; solo en versiones por revisar (lo aprobado es lo que se produce); **solo inserción**. Las imágenes llegan sin metadatos y con una copia reducida para el taller (`vista`, 1200 px). |
| `notas_orden` | Avisos entre áreas sobre una orden. | Hasta 500 caracteres; autor y fecha; **solo inserción**. |
| `materiales_orden` | Materiales e insumos y si están disponibles. | Con etapa: necesarios para iniciarla; sin etapa: necesarios para iniciar la orden. La etapa debe ser de la misma orden. |
| `sesiones` | Sesiones de servidor. | Solo guarda SHA-256 del token; vencimiento obligatorio. |
| `intentos_acceso` | Intentos de ingreso para el bloqueo por fuerza bruta. | Índices por usuario e IP con fecha. |
| `auditoria` | Bitácora de acciones administrativas. | `detalle` JSONB objeto; **solo inserción**. |
| `incidencias` | Cada detención abre una; se resuelve con un comentario (app o WhatsApp) o se cierra al reanudar la etapa. | Una por evento de detención; cerrada = quién, cuándo y vía, todo junto; comentario de 3–500 caracteres obligatorio salvo al reanudar. Migración 012. |
| `eventos_notificacion` | Qué se avisa por WhatsApp, con qué plantilla y a qué capacidad. | Solo con una migración. |
| `notificaciones` | Bandeja de salida de los avisos por WhatsApp. | Un aviso por evento y persona (`UNIQUE`); estado pendiente → enviada → entregada → leída, o fallida tras 5 intentos; token del botón único; se purga a los 90 días. |
| `whatsapp_pendientes` | Quién presionó «Marcar resuelta» y aún debe escribir el comentario. | Uno por teléfono; vence a los 30 minutos. |
| `whatsapp_recibidos` | Mensajes de WhatsApp ya atendidos (Meta reenvía). | Se purgan a los 7 días. |

Vista **`resumen_ordenes`**: por orden calcula estado global (sin_planificar, pendiente, en_proceso, pausada, completada = lista para entregar, entregada, anulada), prioridad, causa y hora de la detención vigente, estado vigente del diseño, etapa actual con su área y responsable, siguiente actividad con su área y avance (completadas / total). Es la base del tablero y de "Mi trabajo".

## Reglas de negocio implementadas en la base

Se implementan en la BD y no solo en la API, para que ningún cliente (ni un error de programación) pueda saltárselas:

| Función | Regla |
|---|---|
| `tiene_capacidad(usuario, capacidad)` | ¿La persona (activa) tiene esa capacidad por su rol? Una capacidad desconocida es un error, no un «no». Todas las funciones de abajo preguntan por capacidades, no por nombres de rol. Migración 010. |
| `impedimento_etapa(etapa, estado, actor)` | La primera razón por la que la etapa no puede pasar a ese estado (permiso, orden cerrada, transición, espera, anteriores sin completar, diseño, materiales) con su mensaje y código; todo NULL = puede. Migración 011. |
| `etapa_disponible(etapa)` · `bloqueo_etapa(etapa)` · `acciones_etapa(etapa, actor)` | Si a la etapa ya le toca según la ruta; su bloqueo (diseño o materiales) y lo que esa persona puede hacer con ella, con el impedimento de cada acción. La API los entrega tal cual y la pantalla solo los muestra (ADR 0001). |
| `cambiar_estado_etapa(etapa, estado, actor, motivo, categoria)` | Máquina de estados (pendiente→en_proceso→pausada/completada; pausada→en_proceso). Rechaza con `impedimento_etapa`, así que acepta exactamente lo que `acciones_etapa` ofrece (CP-ETA-01): capacidad `operar_etapas`, y si la etapa es de otra persona, `operar_cualquier_etapa`; no se inicia si hay etapas anteriores sin completar, si el diseño vigente no está aprobado **o si faltan materiales**, ni en una orden cerrada; pausa con motivo; bloquea la orden (`FOR UPDATE`) para serializar cambios simultáneos; escribe el historial en la misma transacción. |
| `registrar_diseno(orden, actor, descripcion, referencia)` | Numera la versión; impide cambiar el diseño si la producción ya comenzó. |
| `revisar_diseno(diseno, decision, actor, observaciones)` | Solo diseño/administración; solo la última versión; una sola revisión; rechazo con observaciones. |
| `registrar_produccion(etapa, actor, buenas, merma, nota)` | Solo en etapas en proceso, por la persona asignada (o coordinación); merma con explicación; tope = total de unidades de la orden; mismo orden de bloqueo que las transiciones. |
| `estado_diseno(orden)` | Estado vigente: no_requerido, sin_diseno, pendiente, aprobado, rechazado. |
| `cerrar_orden(orden, cierre, actor, motivo)` | Entregar: ventas, coordinación o administración, solo con todas las etapas completadas. Anular: coordinación o administración, con motivo. Definitivo. |
| `adjuntar_archivo_diseno(diseno, actor, nombre, tipo, contenido)` | Perfiles que registran diseño; solo en la versión por revisar; máx. 4 archivos; calcula el SHA-256. |
| `materiales_faltantes(etapa)` | Materiales no disponibles que impiden iniciar la etapa. |
| `agregar_material(orden, actor, etapa, descripcion, cantidad, disponible)` · `quitar_material(material, actor)` | Ventas, coordinación o administración; ventas solo si ninguna etapa comenzó y sin marcarlo disponible; nadie, si la etapa del material ya comenzó (un material general es de la primera etapa). Migración 009. |
| `marcar_material(material, actor, disponible)` | Solo coordinación y administración: marcarlo disponible es lo que desbloquea la etapa. |

Las funciones que modifican (`cambiar_estado_etapa`, `registrar_diseno`, `revisar_diseno`, `registrar_produccion`, `cerrar_orden`, `adjuntar_archivo_diseno` y las de materiales) son `SECURITY DEFINER` con `search_path` fijo: la cuenta de la aplicación puede ejecutarlas, pero no tiene permiso para modificar directamente `etapas_orden.estado`, el cierre de la orden, `historial_etapas`, `disenos`, `archivos_diseno` ni `materiales_orden`.

## Normalización

- **1FN:** valores atómicos; los productos de una orden están en `lineas_orden`, no en columnas repetidas. Las especificaciones varían por producto (talla en textiles, medidas en letreros) y se guardan como **JSONB objeto validado**: es una decisión deliberada para atributos heterogéneos que no se consultan relacionalmente.
- **2FN:** todas las tablas usan clave primaria simple (identidad); no hay dependencias parciales.
- **3FN:** no hay dependencias transitivas: el nombre del área o del rol vive en su tabla y se referencia por FK; el estado global de la orden y el estado del diseño **no se almacenan**, se derivan (vista y función), lo que evita inconsistencias entre la orden y sus etapas.
- **Forma de avance (migración 008):** etapas consecutivas unidas por `en_paralelo` forman un *grupo* (`inicio_grupo`). Una etapa pendiente puede iniciar si todos los grupos anteriores están completos o, si su grupo empieza con traspaso parcial, cuando el grupo anterior ya entregó unidades buenas (`motivo_espera` devuelve el motivo o NULL). `unidades_recibidas` limita lo que `registrar_produccion` acepta, y `cambiar_estado_etapa` no deja completar una etapa antes que las anteriores.
- La ruta modelo (`plantilla_etapas`, con las mismas columnas de forma de avance) se **copia** a `etapas_orden` al crear la orden: así un cambio futuro de la plantilla no altera órdenes en curso (desnormalización controlada, intencional).

## Índices y rendimiento

- Toda clave foránea tiene índice (verificado automáticamente por la prueba CP-BD-06, que detectó y llevó a corregir `usuarios.rol_id`).
- Índices de negocio: `etapas_orden (area_id, estado)` para tableros por área; `historial_etapas (etapa_id, ocurrido_en)`; `ordenes_trabajo (fecha_compromiso)`; únicos funcionales para códigos e identificadores; `intentos_acceso (lower(identificador), ocurrido_en DESC)` para el bloqueo.
- Con 5.000 órdenes y 20.000 etapas, búsqueda, filtro, indicadores y detalle responden en 8–92 ms (CP-CAR-03).
- `statement_timeout = 5 s` por conexión evita consultas descontroladas.

## Privilegios de `kotoduo_app`

| Tabla | SELECT | INSERT | UPDATE | DELETE |
|---|:-:|:-:|:-:|:-:|
| usuarios | ✓ | ✓ | nombre, password_hash, rol_id, activo, area_id, telefono, whatsapp_desde | — |
| areas | ✓ | ✓ | nombre, activa | — |
| ordenes_trabajo | ✓ | ✓ | descripcion, cliente, fecha_compromiso, prioridad (**no cierre**) | — |
| lineas_orden | ✓ | ✓ | producto, cantidad, especificaciones (trigger: antes de producir) | ✓ (ídem) |
| etapas_orden | ✓ | ✓ | actividad, area_id, responsable_id, posicion, en_paralelo, traspaso_parcial (**no estado**) | ✓ (trigger: solo pendientes) |
| tipos_trabajo | ✓ | ✓ | nombre, requiere_diseno, activo | — |
| plantilla_etapas | ✓ | ✓ | — | ✓ (la ruta modelo se reemplaza completa) |
| historial_etapas, disenos, registros_produccion, archivos_diseno | ✓ | — (solo vía funciones) | — | — |
| notas_orden | ✓ | ✓ | — | — |
| materiales_orden | ✓ | — (solo vía funciones) | — | — |
| sesiones, intentos_acceso | ✓ | ✓ | — | ✓ |
| auditoria | ✓ | ✓ | — | — |
| tipos_trabajo, plantilla_etapas, roles | ✓ | — | — | — |
| capacidades, capacidades_rol | ✓ | — (solo con una migración) | — | — |
| incidencias, notificaciones, whatsapp_pendientes, eventos_notificacion | ✓ | — (solo vía funciones) | — | — |
| whatsapp_recibidos | ✓ | ✓ | — | — |
