# Registro de ejecución de pruebas

> Documento generado automáticamente por `scripts/generar_registro.py` a partir de `evidencia/resultados.json`. No editar a mano: volver a ejecutar las pruebas.

- **Fecha de ejecución:** 2026-12-03T22:39:51-03:00
- **Entorno:** Python 3.12.13 · PostgreSQL 16 (pgserver, temporal) · Linux-7.3.6-1-cachyos-x86_64-with-glibc2.44
- **Comando:** `uv run pytest`
- **Resultado:** 118 aprobadas · 0 fallidas · 0 omitidas · 118 ejecuciones en total

Cada ejecución corresponde a una función de prueba; los casos parametrizados (matriz de permisos, valores límite) generan una ejecución por fila.

## Resumen por grupo

| Grupo | Ejecuciones | Aprobadas | Fallidas |
|---|---:|---:|---:|
| CP-AUT · Autenticación y sesiones | 8 | 8 | 0 |
| CP-AUZ · Autorización por perfil y CSRF | 14 | 14 | 0 |
| CP-FUN · Funcionalidad del flujo de negocio | 17 | 17 | 0 |
| CP-BOR · Validación de entradas y casos de borde | 19 | 19 | 0 |
| CP-BD · Integridad y privilegios en la base de datos | 6 | 6 | 0 |
| CP-SEG · Seguridad de aplicación (OWASP) | 9 | 9 | 0 |
| CP-PRO · Registro de producción (buenas y merma) | 8 | 8 | 0 |
| CP-NEG · Operación diaria: diseño con imagen, toma de trabajo, notas, prioridad, cierre, productos, ruta, materiales y detenciones | 20 | 20 | 0 |
| CP-CON · Concurrencia | 1 | 1 | 0 |
| CP-CAR · Carga, estrés y volumen | 3 | 3 | 0 |
| CP-IND · Indicadores de gestión | 9 | 9 | 0 |
| CP-PRI · Protección de datos personales (Ley 21.719) | 4 | 4 | 0 |

## CP-AUT · Autenticación y sesiones

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-AUT-01 | Ingreso con credenciales válidas | usuario "coordinacion", contraseña de demostración. | HTTP 200, perfil de coordinación, cookie HttpOnly + SameSite=Strict y token CSRF. | HTTP 200; rol=coordinacion; cookie: HttpOnly; Max-Age=36000; Path=/; SameSite=strict | ✅ Aprobada | 0.05 s |
| CP-AUT-02 | Contraseña incorrecta y usuario inexistente no se distinguen | "ventas" con contraseña errónea; "noexiste" con cualquier contraseña. | ambos HTTP 401 con el mismo mensaje (no se revela qué cuentas existen). | HTTP 401/401; mensaje='Usuario o contraseña incorrectos' en ambos | ✅ Aprobada | 0.08 s |
| CP-AUT-03 | Bloqueo temporal tras 5 intentos fallidos (fuerza bruta) | cuenta nueva "bloqueo.prueba"; 5 contraseñas erróneas y luego la correcta. | intentos 1-5 → 401; intento 6 con la contraseña correcta → 429. | Intentos fallidos: [401, 401, 401, 401, 401]; intento correcto posterior: HTTP 429 ('Demasiados intentos fallidos. Espere 15 minutos.') | ✅ Aprobada | 0.31 s |
| CP-AUT-04 | Contraseñas y tokens no se guardan en claro | sesión nueva de "diseno"; consulta directa a usuarios y sesiones. | password_hash con prefijo $argon2id$; la tabla sesiones no contiene el token de la cookie. | hash='$argon2id$v=19$m=65536,t=3,p=4…'; coincidencias del token en claro en sesiones: 0 | ✅ Aprobada | 0.04 s |
| CP-AUT-05 | Cerrar sesión invalida el token en el servidor | ingreso de "ventas", DELETE /api/sesion y reutilización de la cookie anterior. | 204 al cerrar; la cookie copiada recibe 401. | cierre HTTP 204; reutilizar token → HTTP 401 | ✅ Aprobada | 0.05 s |
| CP-AUT-06 | Una cuenta desactivada pierde el acceso de inmediato | admin crea "temporal.prueba", esta ingresa; admin la desactiva. | la sesión abierta recibe 401 y un nuevo ingreso recibe 401. | sesión abierta → HTTP 401; nuevo ingreso → HTTP 401 | ✅ Aprobada | 0.14 s |
| CP-AUT-07 | Cambiar la contraseña cierra las demás sesiones | cuenta "cambio.prueba" con dos sesiones; cambio de contraseña desde la primera. | 204; la segunda sesión recibe 401; ingreso con la contraseña nueva → 200. | cambio HTTP 204; otra sesión → 401; nueva clave → 200 | ✅ Aprobada | 0.24 s |
| CP-AUT-08 | Política mínima de contraseñas | admin intenta crear una cuenta con contraseña "corta123" (8 caracteres). | HTTP 422 indicando el campo password. | HTTP 422; campo=password | ✅ Aprobada | 0.00 s |

## CP-AUZ · Autorización por perfil y CSRF

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-AUZ-01 | Matriz de permisos por perfil | cada combinación perfil / operación de la tabla MATRIZ. | 403 cuando el perfil no tiene la atribución; 200/201 cuando sí. | operacion POST /api/ordenes → HTTP 403 | ✅ Aprobada | 0.04 s |
| CP-AUZ-01 | Matriz de permisos por perfil | cada combinación perfil / operación de la tabla MATRIZ. | 403 cuando el perfil no tiene la atribución; 200/201 cuando sí. | diseno POST /api/ordenes → HTTP 403 | ✅ Aprobada | 0.04 s |
| CP-AUZ-01 | Matriz de permisos por perfil | cada combinación perfil / operación de la tabla MATRIZ. | 403 cuando el perfil no tiene la atribución; 200/201 cuando sí. | ventas POST /api/ordenes → HTTP 201 | ✅ Aprobada | 0.05 s |
| CP-AUZ-01 | Matriz de permisos por perfil | cada combinación perfil / operación de la tabla MATRIZ. | 403 cuando el perfil no tiene la atribución; 200/201 cuando sí. | ventas GET /api/admin/usuarios → HTTP 403 | ✅ Aprobada | 0.00 s |
| CP-AUZ-01 | Matriz de permisos por perfil | cada combinación perfil / operación de la tabla MATRIZ. | 403 cuando el perfil no tiene la atribución; 200/201 cuando sí. | coordinacion GET /api/admin/usuarios → HTTP 403 | ✅ Aprobada | 0.04 s |
| CP-AUZ-01 | Matriz de permisos por perfil | cada combinación perfil / operación de la tabla MATRIZ. | 403 cuando el perfil no tiene la atribución; 200/201 cuando sí. | operacion GET /api/personas → HTTP 403 | ✅ Aprobada | 0.00 s |
| CP-AUZ-01 | Matriz de permisos por perfil | cada combinación perfil / operación de la tabla MATRIZ. | 403 cuando el perfil no tiene la atribución; 200/201 cuando sí. | ventas POST /api/ordenes/1/etapas → HTTP 403 | ✅ Aprobada | 0.00 s |
| CP-AUZ-01 | Matriz de permisos por perfil | cada combinación perfil / operación de la tabla MATRIZ. | 403 cuando el perfil no tiene la atribución; 200/201 cuando sí. | operacion GET /api/mi-trabajo → HTTP 200 | ✅ Aprobada | 0.01 s |
| CP-AUZ-01 | Matriz de permisos por perfil | cada combinación perfil / operación de la tabla MATRIZ. | 403 cuando el perfil no tiene la atribución; 200/201 cuando sí. | ventas GET /api/mi-trabajo → HTTP 403 | ✅ Aprobada | 0.00 s |
| CP-AUZ-02 | Toda la API exige sesión | GET /api/ordenes, /api/mi-trabajo y /api/admin/usuarios sin cookie. | HTTP 401 en las tres. | códigos: [401, 401, 401] | ✅ Aprobada | 0.01 s |
| CP-AUZ-03 | Operaciones de escritura sin token CSRF o con token falso | sesión válida de "ventas"; POST /api/ordenes sin cabecera X-CSRF-Token y con un valor inventado. | HTTP 403 en ambos casos y la orden no se crea. | sin token → 403; token falso → 403; órdenes creadas: 0 | ✅ Aprobada | 0.01 s |
| CP-AUZ-04 | Un operario no puede mover etapas asignadas a otra persona | "rjara" intenta completar la etapa "Bordar prendas" de OT-2026-0101 (asignada a "lmunoz"). | HTTP 403 "Etapa no asignada al usuario" (validado dentro de la BD). | HTTP 403: Etapa no asignada al usuario | ✅ Aprobada | 0.01 s |
| CP-AUZ-05 | Solo diseño aprueba diseños | "ventas" intenta aprobar la versión pendiente de OT-2026-0102. | HTTP 403; la versión sigue pendiente. | HTTP 403; estado del diseño después: pendiente | ✅ Aprobada | 0.01 s |
| CP-AUZ-06 | El administrador no puede desactivar su propia cuenta | "admin" envía PATCH activo=false sobre sí mismo. | HTTP 409 (evita quedar sin administración). | HTTP 409: No puede desactivar ni quitar el rol de administración a su propia cuenta | ✅ Aprobada | 0.00 s |

## CP-FUN · Funcionalidad del flujo de negocio

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-FUN-01 | Ventas registra una orden y se carga la ruta del tipo de trabajo | código "flujo-01" (minúsculas), cliente Club Prueba, tipo Bordado industrial, 2 productos con especificaciones. | HTTP 201; código normalizado a FLUJO-01; 4 etapas de la plantilla; estado "pendiente"; diseño "sin_diseno". | HTTP 201; código=FLUJO-01; etapas=4; estado=pendiente; diseño=sin_diseno; actual='Preparar matriz y cargar diseño en bordadora' en Bordado | ✅ Aprobada | 0.01 s |
| CP-FUN-02 | Coordinación asigna un responsable a cada etapa | lmunoz para etapas de Bordado; rjara para Terminaciones y Despacho. | HTTP 200 en cada asignación; la orden informa responsable actual "Luis Muñoz". | asignaciones: [200, 200, 200, 200]; responsable actual: Luis Muñoz | ✅ Aprobada | 0.03 s |
| CP-FUN-03 | No se puede iniciar producción sin diseño aprobado | lmunoz intenta iniciar la primera etapa de FLUJO-01 (diseño "sin_diseno"). | HTTP 409 "El diseño de la orden no está aprobado"; la etapa sigue pendiente; sin historial. | HTTP 409: El diseño de la orden no está aprobado; etapa=pendiente; historial=0 | ✅ Aprobada | 0.06 s |
| CP-FUN-04 | Diseño registra versión 1 y la rechaza; el rechazo exige observaciones | diseno registra "Logo v1"; rechaza sin observaciones y luego con "Ajustar tamaño". | sin observaciones → 409; con observaciones → 200; estado de diseño "rechazado". | sin observaciones → 409 (El rechazo requiere observaciones); con observaciones → 200; estado=rechazado | ✅ Aprobada | 0.02 s |
| CP-FUN-05 | Se aprueba la versión 2 y no se puede revisar dos veces | diseno registra "Logo v2" y la aprueba; intenta aprobarla de nuevo; intenta revisar la v1 antigua. | aprobación 200; segunda revisión 409; revisar versión antigua 409; estado de diseño "aprobado". | aprobar v2 → 200; repetir → 409; revisar v1 → 409; estado=aprobado | ✅ Aprobada | 0.03 s |
| CP-FUN-06 | No se puede iniciar una etapa si la anterior no está completada | coordinacion intenta iniciar la etapa 2 de FLUJO-01 con la etapa 1 pendiente. | HTTP 409 "Existen etapas anteriores sin completar". | HTTP 409: Existen etapas anteriores sin completar | ✅ Aprobada | 0.01 s |
| CP-FUN-07 | Operario inicia, detiene con motivo, reanuda y completa su etapa | lmunoz sobre la etapa 1; pausa sin motivo, pausa con "Rotura de aguja", reanudar, completar. | iniciar 200; pausa sin motivo 422; pausa con motivo 200; reanudar 200; completar 200 y la respuesta indica la nueva actividad actual "Bordar prendas". | códigos [200, 422, 200, 200, 200]; ahora: 'Bordar prendas', luego: 'Revisar calidad y cortar hilos' (Terminaciones) | ✅ Aprobada | 0.05 s |
| CP-FUN-08 | Transiciones no permitidas por la máquina de estados | completar una etapa pendiente (etapa 2); reabrir una completada (etapa 1). | HTTP 409 en ambas. | pendiente→completada: 409 (Transición no permitida: pendiente -> completada); completada→en_proceso: 409 | ✅ Aprobada | 0.01 s |
| CP-FUN-09 | "Mi trabajo" muestra la etapa disponible y lo que sigue | GET /api/mi-trabajo como lmunoz. | aparece FLUJO-01 "Bordar prendas" como actual, con siguiente "Revisar calidad y cortar hilos" en Terminaciones. | FLUJO-01: 'Bordar prendas' → luego 'Revisar calidad y cortar hilos' (Terminaciones) | ✅ Aprobada | 0.01 s |
| CP-FUN-10 | Completar toda la ruta y consultar el historial | cada responsable inicia y completa las etapas 2, 3 y 4. | la orden queda "completada" (4 de 4); el historial registra 10 eventos con actor y el motivo "Rotura de aguja"; diseño ya no admite nuevas versiones (409). | estado=completada (4/4); eventos=10; motivos=['Rotura de aguja']; nueva versión de diseño → 409 | ✅ Aprobada | 0.04 s |
| CP-FUN-11 | Tablero: búsqueda y filtros | q="san josé"; estado=pausada; diseño=rechazado; indicadores. | OT-2026-0101; OT-2026-0103; OT-2026-0104; indicador "pausadas" = 1. | q → ['OT-2026-0101']; pausada → ['OT-2026-0103']; rechazado → ['OT-2026-0104']; indicadores={'en_proceso': 1, 'pausadas': 1, 'por_iniciar': 4, 'completadas': 2, 'diseno_pendiente': 4, 'atrasadas': 0, 'urgentes': 2} | ✅ Aprobada | 0.02 s |
| CP-FUN-12 | Coordinación arma la ruta de una orden sin tipo y quita una etapa pendiente | OT-2026-0106 (sin planificar): agrega "Imprimir pendones" (Impresión) y "Despachar" (Despacho); quita la segunda. | 201, 201, 204; la orden queda con 1 etapa y estado "pendiente". | 201, 201, 204; etapas=1; estado=pendiente | ✅ Aprobada | 0.03 s |
| CP-FUN-13 | Las acciones administrativas quedan en la bitácora | GET /api/ordenes/{FLUJO-01} como coordinación (sección auditoría). | incluye crear, editar_etapa, registrar_diseno y revisar_diseno con su actor. | 9 registros; acciones: ['crear', 'editar_etapa', 'registrar_diseno', 'revisar_diseno'] | ✅ Aprobada | 0.01 s |
| CP-FUN-14 | Ventas corrige datos de una orden y el cambio queda auditado | OT-2026-0106: nueva fecha de compromiso 2026-12-20 y descripción corregida; luego descripción vacía. | 200 con los datos nuevos; descripción vacía → 422; auditoría registra "editar". | edición → 200 (compromiso 2026-12-20); vacía → 422; auditado: sí | ✅ Aprobada | 0.02 s |
| CP-FUN-15 | Administración crea y desactiva un área; un área inactiva no se usa en rutas | área "SER" Serigrafía; se desactiva; coordinación intenta agregar una etapa en ella. | 201, 200 (activa=false) y 422 "Área inexistente o inactiva". | crear → 201 (SER); desactivar → 200; usar inactiva → 422 | ✅ Aprobada | 0.02 s |
| CP-FUN-16 | Solo personas de operación o coordinación pueden ser responsables de etapa | coordinación asigna a "Tomás Vera" (ventas) una etapa pendiente de OT-2026-0102. | HTTP 422; la asignación no cambia. | HTTP 422: El responsable debe ser un usuario activo de operación o coordinación | ✅ Aprobada | 0.02 s |
| CP-FUN-17 | Cada indicador del tablero muestra las mismas órdenes que cuenta | indicadores y sus filtros equivalentes (varios valores de estado/diseño y atrasadas) (hallazgo AUD-02). | para los 7 indicadores (incluye urgentes y listas para entregar), cantidad del indicador = cantidad de órdenes filtradas. | en_proceso: 1=1; pausadas: 1=1; por_iniciar: 4=4; diseno_pendiente: 4=4; atrasadas: 0=0; urgentes: 2=2; completadas: 2=2 | ✅ Aprobada | 0.04 s |

## CP-BOR · Validación de entradas y casos de borde

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | cantidad cero: HTTP 422 (lineas.0.cantidad) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | cantidad negativa: HTTP 422 (lineas.0.cantidad) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | cantidad máxima 100000: HTTP 201 (BORDE-03) | ✅ Aprobada | 0.01 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | cantidad 100001: HTTP 422 (lineas.0.cantidad) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | sin productos: HTTP 422 (lineas) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | descripción 500 caracteres: HTTP 201 (BORDE-06) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | descripción 501 caracteres: HTTP 422 (descripcion) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | descripción solo espacios: HTTP 422 (descripcion) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | código con espacios internos: HTTP 422 (codigo) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | código con comillas: HTTP 422 (codigo) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | campo no previsto (precio): HTTP 422 (precio) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | especificaciones con 21 datos: HTTP 422 (lineas.0.especificaciones) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | fecha año 1900: HTTP 422 (fecha_compromiso) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | fecha inválida 2026-02-30: HTTP 422 (fecha_compromiso) | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | tipo de trabajo inexistente: HTTP 422 () | ✅ Aprobada | 0.00 s |
| CP-BOR-01 | Validación de valores límite al registrar una orden | cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos). | 201 en el límite válido; 422 con el campo indicado fuera de él. | cantidad como texto: HTTP 422 (lineas.0.cantidad) | ✅ Aprobada | 0.00 s |
| CP-BOR-02 | Código de orden único sin importar mayúsculas ni espacios | "ot-2026-0101 " (ya existe OT-2026-0101). | HTTP 409 "Ya existe un registro...". | HTTP 409: Ya existe un registro con ese código o identificador | ✅ Aprobada | 0.00 s |
| CP-BOR-03 | Identificador de usuario único sin distinguir mayúsculas | admin crea "LMUNOZ" (ya existe "lmunoz"). | HTTP 409. | HTTP 409: Ya existe un registro con ese código o identificador | ✅ Aprobada | 0.04 s |
| CP-BOR-04 | Recursos inexistentes | GET orden 999999; transición de etapa 999999; revisión de diseño 999999. | HTTP 404 en los tres. | códigos: [404, 404, 404] | ✅ Aprobada | 0.01 s |

## CP-BD · Integridad y privilegios en la base de datos

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-BD-01 | La cuenta de la aplicación no puede cambiar estados directamente | con la cuenta kotoduo_app: UPDATE etapas_orden SET estado='completada'. | error de privilegios (42501); el estado solo cambia con cambiar_estado_etapa(). | InsufficientPrivilege: permission denied for table etapas_orden | ✅ Aprobada | 0.00 s |
| CP-BD-02 | El historial y la auditoría son de solo inserción | (a) kotoduo_app intenta UPDATE/DELETE en historial_etapas; (b) el propietario intenta DELETE en historial y auditoria. | (a) sin privilegios; (b) el trigger lo impide incluso al propietario. | app: privilegio denegado; app: privilegio denegado; propietario: La tabla historial_etapas es de solo inserción; propietario: La tabla auditoria es de solo inserción | ✅ Aprobada | 0.00 s |
| CP-BD-03 | Los diseños no se insertan ni aprueban por fuera de las funciones | kotoduo_app intenta INSERT en disenos y UPDATE estado='aprobado'. | privilegio denegado en ambos. | INSERT y UPDATE rechazados por privilegios | ✅ Aprobada | 0.00 s |
| CP-BD-04 | Una etapa iniciada no se elimina ni cambia de área | coordinacion intenta DELETE y cambiar área de la etapa en proceso de OT-2026-0101. | HTTP 409 en ambos (trigger proteger_etapa_iniciada); reasignar responsable sí se permite (200). | eliminar → 409; cambiar área → 409 (Una etapa iniciada no cambia de actividad, área ni posición); reasignar → 200 | ✅ Aprobada | 0.02 s |
| CP-BD-05 | La BD rechaza datos inválidos aunque se salte la API | inserciones directas con cantidad 0, especificaciones como arreglo, rol inexistente y rechazo de diseño sin observaciones. | CheckViolation en los cuatro casos. | cantidad 0: CheckViolation; especificaciones arreglo: CheckViolation; rol inexistente: CheckViolation; rechazo sin observaciones: CheckViolation | ✅ Aprobada | 0.00 s |
| CP-BD-06 | Toda clave foránea tiene índice y las tablas tienen clave primaria | consulta al catálogo de PostgreSQL sobre el esquema kotoduo. | 0 claves foráneas sin índice que comience por esa columna; 0 tablas sin PK. | 27 claves foráneas, todas indexadas; tablas sin PK: 0 | ✅ Aprobada | 0.00 s |

## CP-SEG · Seguridad de aplicación (OWASP)

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-SEG-01 | Inyección SQL en la búsqueda del tablero | q = "' OR 1=1; DROP TABLE kotoduo.ordenes_trabajo; --" y q = "%". | HTTP 200 con 0 resultados (el texto se trata como dato); la tabla sigue existiendo. | HTTP 200, 0 resultados; '%' → 0 resultados; tabla intacta=True | ✅ Aprobada | 0.01 s |
| CP-SEG-02 | Contenido con HTML/JS no se ejecuta | orden con cliente "<img src=x onerror=alert(1)>". | se almacena literal; la interfaz usa textContent (app.js no usa innerHTML) y la CSP prohíbe scripts en línea. | almacenado literal; asignaciones innerHTML/eval/document.write en app.js: 0; CSP: script-src 'self' 'wasm-unsafe-eval' | ✅ Aprobada | 0.02 s |
| CP-SEG-03 | Cabeceras de seguridad HTTP | GET / y GET /api/salud. | CSP, X-Content-Type-Options=nosniff, X-Frame-Options=DENY, Referrer-Policy=no-referrer, aislamiento COEP/CORP; API con Cache-Control=no-store y la versión instalada. | nosniff, DENY, no-referrer, CSP con frame-ancestors 'none', COEP require-corp, CORP same-origin; API Cache-Control=no-store; versión 1.1.0 | ✅ Aprobada | 0.01 s |
| CP-SEG-04 | Rechazo de solicitudes desproporcionadas | POST /api/ordenes con un cuerpo de ~100 KB. | HTTP 413 antes de procesar los datos. | HTTP 413: Solicitud demasiado grande | ✅ Aprobada | 0.00 s |
| CP-SEG-05 | Los errores no exponen SQL ni estructura interna | código duplicado (violación UNIQUE) y especificaciones vacías. | mensajes en español sin nombres de restricciones, tablas ni sentencias SQL. | HTTP 409: Ya existe un registro con ese código o identificador | ✅ Aprobada | 0.00 s |
| CP-SEG-06 | Exposición mínima de datos | GET /api/personas (coordinación) y GET /api/admin/usuarios (admin). | ninguna respuesta contiene password_hash; las órdenes no tienen campos de contacto ni montos. | sin hashes en respuestas; orden sin campos de contacto ni dinero | ✅ Aprobada | 0.01 s |
| CP-SEG-07 | La documentación OpenAPI está disponible para el equipo | GET /api/openapi.json. | HTTP 200 con las rutas de órdenes, etapas y diseño documentadas. | HTTP 200; 34 rutas documentadas | ✅ Aprobada | 0.04 s |
| CP-SEG-08 | El límite de tamaño no se evade con Transfer-Encoding: chunked | POST /api/ordenes de ~2 MB enviado por partes, sin cabecera Content-Length (hallazgo AUD-01). | HTTP 413; el cuerpo no se procesa. | HTTP 413: Solicitud demasiado grande (sin Content-Length) | ✅ Aprobada | 0.01 s |
| CP-SEG-09 | La bitácora administrativa no se entrega a perfiles operativos | GET /api/ordenes/1 como operación (rjara) y como coordinación (hallazgo AUD-03). | operación recibe auditoría vacía; coordinación la recibe completa. | operación: 0 registros; coordinación: 2 registros | ✅ Aprobada | 0.01 s |

## CP-PRO · Registro de producción (buenas y merma)

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-PRO-01 | El operario ve el avance de su etapa | "Mi trabajo" de lmunoz; OT-2026-0101 (60 unidades) con 35 buenas y 2 de merma cargadas en la demo. | la etapa actual informa buenas=35, merma=2, cantidad_total=60. | 35 buenas, 2 merma de 60 | ✅ Aprobada | 0.07 s |
| CP-PRO-02 | Registrar unidades buenas y merma con explicación | lmunoz registra 10 buenas y luego 5 buenas + 1 merma "Mancha de aceite" en OT-2026-0101. | 201 en ambos; acumulado 50 buenas y 3 merma; el detalle lista los registros con actor y nota. | 201, 201; acumulado 50 buenas / 3 merma; 4 registros | ✅ Aprobada | 0.03 s |
| CP-PRO-03 | Reglas del registro de producción | sobre OT-2026-0101 (50 de 60 buenas): 0+0; merma sin nota; buenas negativas; 11 buenas (sumaría 61 > 60). | 422 en las tres primeras (API); 409 al superar el total de la orden (regla de la BD). | {'buenas': 0, 'merma': 0} → HTTP 422: Datos no válidos | ✅ Aprobada | 0.02 s |
| CP-PRO-03 | Reglas del registro de producción | sobre OT-2026-0101 (50 de 60 buenas): 0+0; merma sin nota; buenas negativas; 11 buenas (sumaría 61 > 60). | 422 en las tres primeras (API); 409 al superar el total de la orden (regla de la BD). | {'merma': 2} → HTTP 422: Datos no válidos | ✅ Aprobada | 0.02 s |
| CP-PRO-03 | Reglas del registro de producción | sobre OT-2026-0101 (50 de 60 buenas): 0+0; merma sin nota; buenas negativas; 11 buenas (sumaría 61 > 60). | 422 en las tres primeras (API); 409 al superar el total de la orden (regla de la BD). | {'buenas': -1} → HTTP 422: Datos no válidos | ✅ Aprobada | 0.02 s |
| CP-PRO-03 | Reglas del registro de producción | sobre OT-2026-0101 (50 de 60 buenas): 0+0; merma sin nota; buenas negativas; 11 buenas (sumaría 61 > 60). | 422 en las tres primeras (API); 409 al superar el total de la orden (regla de la BD). | {'buenas': 11} → HTTP 409: Las unidades buenas (61) superarían el total de la orden (60) | ✅ Aprobada | 0.02 s |
| CP-PRO-04 | Solo se registra producción en etapas en proceso y por su responsable | coordinación en la etapa siguiente (pendiente) de OT-2026-0101; rjara en la etapa actual (asignada a lmunoz); ventas. | 409 (no está en proceso); 403 (no asignada); 403 (perfil sin permiso). | pendiente → 409; no asignada → 403; ventas → 403 | ✅ Aprobada | 0.02 s |
| CP-PRO-05 | Los registros de producción no se insertan por fuera ni se modifican | kotoduo_app intenta INSERT directo; el propietario intenta UPDATE. | privilegio denegado y bloqueo del trigger de solo inserción. | INSERT app: denegado; UPDATE propietario: La tabla registros_produccion es de solo inserción | ✅ Aprobada | 0.00 s |

## CP-NEG · Operación diaria: diseño con imagen, toma de trabajo, notas, prioridad, cierre, productos, ruta, materiales y detenciones

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-NEG-01 | El diseño se adjunta como imagen y el operario la ve | coordinación crea ARCH-01; ventas registra la versión y sube un PNG; lmunoz (operación) la descarga. | 201 con SHA-256 calculado por la BD igual al del archivo; GET devuelve los mismos bytes, image/png y CSP sandbox. | 201; sha256 8c6806d8d609… coincide; operario GET 200 image/png, 72 bytes, CSP con sandbox | ✅ Aprobada | 0.05 s |
| CP-NEG-02 | Solo se aceptan imágenes y PDF reales de hasta 5 MB | sobre una versión pendiente de ARCH-01: SVG, HTML con cabecera image/png, PDF declarado PNG, cuerpo vacío, PNG de 5 MB + 8 bytes. | 415 si el tipo o la firma no corresponden; 422 vacío; 413 sobre el límite. | image/svg+xml, 21 bytes → HTTP 415 | ✅ Aprobada | 0.02 s |
| CP-NEG-02 | Solo se aceptan imágenes y PDF reales de hasta 5 MB | sobre una versión pendiente de ARCH-01: SVG, HTML con cabecera image/png, PDF declarado PNG, cuerpo vacío, PNG de 5 MB + 8 bytes. | 415 si el tipo o la firma no corresponden; 422 vacío; 413 sobre el límite. | image/png, 31 bytes → HTTP 415 | ✅ Aprobada | 0.02 s |
| CP-NEG-02 | Solo se aceptan imágenes y PDF reales de hasta 5 MB | sobre una versión pendiente de ARCH-01: SVG, HTML con cabecera image/png, PDF declarado PNG, cuerpo vacío, PNG de 5 MB + 8 bytes. | 415 si el tipo o la firma no corresponden; 422 vacío; 413 sobre el límite. | image/png, 18 bytes → HTTP 415 | ✅ Aprobada | 0.02 s |
| CP-NEG-02 | Solo se aceptan imágenes y PDF reales de hasta 5 MB | sobre una versión pendiente de ARCH-01: SVG, HTML con cabecera image/png, PDF declarado PNG, cuerpo vacío, PNG de 5 MB + 8 bytes. | 415 si el tipo o la firma no corresponden; 422 vacío; 413 sobre el límite. | image/png, 0 bytes → HTTP 422 | ✅ Aprobada | 0.02 s |
| CP-NEG-02 | Solo se aceptan imágenes y PDF reales de hasta 5 MB | sobre una versión pendiente de ARCH-01: SVG, HTML con cabecera image/png, PDF declarado PNG, cuerpo vacío, PNG de 5 MB + 8 bytes. | 415 si el tipo o la firma no corresponden; 422 vacío; 413 sobre el límite. | image/png, 5242888 bytes → HTTP 413 | ✅ Aprobada | 0.02 s |
| CP-NEG-03 | El archivo aprobado no cambia | operación intenta subir; diseño aprueba ARCH-01 y luego ventas intenta adjuntar otro archivo; la cuenta de la app intenta borrar el archivo. | 403 para operación; 409 tras la aprobación; la BD rechaza el DELETE (solo inserción). | operación 403; versión aprobada 409 (Solo se adjuntan archivos a una versión por revisar); DELETE directo rechazado | ✅ Aprobada | 0.03 s |
| CP-NEG-04 | El operario toma una etapa sin responsable de su área | OT-2026-0102 "Imprimir papel de transferencia" (Sublimación, sin responsable). lmunoz (Bordado) intenta; aperez (Sublimación) la toma; aperez repite. | 409 para lmunoz (otra área); 200 para aperez y la etapa queda a su nombre; 409 al repetir (ya tiene responsable). | otra área 409; aperez 200 (aparece en su lista); repetir 409 | ✅ Aprobada | 0.07 s |
| CP-NEG-05 | Tomar trabajo es una acción del operario | ventas y diseño intentan POST /api/etapas/{id}/tomar. | 403 en ambos. | ventas 403; diseño 403 | ✅ Aprobada | 0.02 s |
| CP-NEG-06 | Notas entre áreas en la orden | lmunoz (operación) publica una nota en OT-2026-0101; nota vacía; la app intenta editar una nota en la BD. | 201 y la nota aparece primero con autor y perfil; 422 vacía; UPDATE rechazado (solo inserción). | 201; vacía 422; primera nota de Luis Muñoz (operacion); UPDATE rechazado | ✅ Aprobada | 0.02 s |
| CP-NEG-07 | Lo urgente pasa primero | coordinación crea URG-01 urgente con compromiso lejano; luego la cambia a normal. | aparece antes que las órdenes normales en el tablero; el filtro prioridad=urgente la incluye; tras el cambio deja de estar. | posición 2 (primera normal en 3); urgentes antes: ['OT-2026-0103', 'OT-2026-0101', 'URG-01']; después: ['OT-2026-0103', 'OT-2026-0101'] | ✅ Aprobada | 0.17 s |
| CP-NEG-08 | Registrar la entrega de una orden lista | ventas entrega OT-2026-0105 (todas las etapas completas) y OT-2026-0104 (incompleta). | 0105 → 200, estado "entregada", sale del tablero y aparece al filtrar estado=entregada; 0104 → 409. | 0105 200 → entregada; 0104 409: Solo se entrega una orden con todas sus etapas completadas; filtro entregada = ['OT-2026-0105'] | ✅ Aprobada | 0.10 s |
| CP-NEG-09 | Anular exige motivo y congela la orden | ANU-01 en curso: ventas intenta anular; coordinación sin motivo; con motivo; luego se intenta avanzar la etapa, editar y producir. | 403 ventas; 422 sin motivo; 200 anulada; las tres acciones posteriores 409; desaparece de "Mi trabajo". | ventas 403; sin motivo 422; anulada 200; avanzar/editar/producir → (409, 409, 409) | ✅ Aprobada | 0.05 s |
| CP-NEG-10 | La BD impide reabrir o cambiar el cierre directamente | con la cuenta de la app: UPDATE cierre = NULL en OT-2026-0105 y UPDATE de la descripción de ANU-01. | el primero sin privilegio (columna no concedida); el segundo rechazado por el trigger de orden cerrada. | cierre: permission denied; descripción: 'La orden está anulada y ya no se modifica' | ✅ Aprobada | 0.00 s |
| CP-NEG-11 | Los productos se corrigen hasta que la producción comienza | EDI-01: ventas cambia la cantidad a 12 y agrega un producto; se inicia la primera etapa; vuelve a editar y a quitar. | 200 y 201 antes de iniciar (total 17 unidades); 409 en ambos después. | antes: 200, 201 (total 17); después: 409, 409 | ✅ Aprobada | 0.05 s |
| CP-NEG-12 | Coordinación reordena la ruta | RUT-01 con Paso 1 (CON), Paso 2 (TER), Paso 3 (DES): baja Paso 1; sube el primero; inicia la etapa actual y la intenta bajar. | orden Paso 2, Paso 1, Paso 3; 409 en el extremo; 409 al mover una etapa iniciada. | 200 → ['Paso 2', 'Paso 1', 'Paso 3']; extremo 409; iniciada 409 | ✅ Aprobada | 0.05 s |
| CP-NEG-13 | No se inicia sin los materiales | MAT-01 con material general "Gabardina negra" (falta) y uno para el Paso 2 "Etiquetas" (falta). Se inicia Paso 1; se marca la gabardina; se reintenta; se completa y se inicia Paso 2. | 409 "Faltan materiales: Gabardina negra"; 200 tras marcarla; Paso 2 → 409 "Faltan materiales: Etiquetas". | 409: Faltan materiales: Gabardina negra; tras marcar 200; Paso 2 409: Faltan materiales: Etiquetas | ✅ Aprobada | 0.06 s |
| CP-NEG-14 | Un material no puede apuntar a una etapa de otra orden | material de MAT-01 asociado a una etapa de RUT-01; operación intenta agregar material. | 409 (regla de la BD); 403 para operación. | etapa ajena 409: La etapa no pertenece a la orden; operación 403 | ✅ Aprobada | 0.03 s |
| CP-NEG-15 | La detención se clasifica y el tablero muestra cuál y desde cuándo | DET-01 en proceso: se detiene con categoría "maquina"; luego otra orden con categoría inválida y otra sin categoría. | el tablero muestra categoria_detencion=maquina, motivo y detenida_desde; 422 inválida; sin categoría se guarda "otro". | tablero: maquina / 'Se cortó la correa' desde 2026-12-03T22:39:50; inválida 422; sin categoría → otro | ✅ Aprobada | 0.07 s |
| CP-NEG-16 | El límite de 5 MB aplica solo a la subida de archivos | nota con cuerpo de 100 KB (otras rutas siguen limitadas a 64 KB). | 413. | 100 KB en /notas → HTTP 413 | ✅ Aprobada | 0.01 s |

## CP-CON · Concurrencia

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-CON-01 | Dos personas inician la misma etapa al mismo tiempo | orden CONC-01 sin diseño requerido; 10 solicitudes simultáneas de "iniciar" sobre su primera etapa. | exactamente 1 respuesta 200 y 9 respuestas 409; un solo evento en el historial. | 200 x1, 409 x9; eventos en historial: 1 | ✅ Aprobada | 0.54 s |

## CP-CAR · Carga, estrés y volumen

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-CAR-01 | Estrés de lectura: 20 usuarios consultando el tablero | 20 hilos concurrentes, 400 solicitudes en total a GET /api/ordenes y /api/mi-trabajo. | 100 % de respuestas 200; percentil 95 de latencia < 1 s. | 400/400 respuestas 200; p50=43 ms; p95=67 ms; 446 solicitudes/s | ✅ Aprobada | 1.84 s |
| CP-CAR-02 | Estrés de escritura: 100 órdenes registradas en paralelo | 10 hilos de "ventas" creando CARGA-000 a CARGA-099. | 100 respuestas 201, sin códigos duplicados ni errores 5xx; p95 < 2 s. | 201 x100; p95=26 ms | ✅ Aprobada | 0.66 s |
| CP-CAR-03 | Rendimiento con volumen: 5.000 órdenes y 20.000 etapas | carga masiva directa en la BD; luego búsqueda, filtro por estado y detalle vía API. | cada consulta responde 200 en menos de 1,5 s. | búsqueda: 8 ms; filtro estado: 85 ms; indicadores: 68 ms; detalle: 8 ms | ✅ Aprobada | 0.79 s |

## CP-IND · Indicadores de gestión

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-IND-01 | Coordinación ve los indicadores del taller | GET /api/indicadores?dias=120 como coordinacion, con el historial de demostración (46 órdenes cerradas). | 200; entregas, cumplimiento, días promedio, merma y detenciones calculados; una fila por área con espera, trabajo y detención. | 45 entregadas (80.0 % a tiempo), 4.5 días promedio, merma 2.5 %, 32 detenciones; 8 áreas; mayor tiempo total: Confección | ✅ Aprobada | 0.01 s |
| CP-IND-02 | Los indicadores cuadran entre sí | misma consulta; se suman las series de cada gráfico. | a tiempo + atrasadas por semana = entregadas; merma por área = merma total; detenciones por causa = total. | semanas 45 = entregadas 45; merma 151 = 151; detenciones 32 = 32 | ✅ Aprobada | 0.01 s |
| CP-IND-03 | El período acota los datos | dias=7, 30 y 365. | las entregas crecen (o se mantienen) al ampliar el período; dias=3 y dias=400 → 422. | entregadas 7 d = 1, 30 d = 11, 365 d = 45; fuera de rango → (422, 422) | ✅ Aprobada | 0.04 s |
| CP-IND-04 | Solo coordinación y administración ven los indicadores | GET /api/indicadores con cada perfil. | administración y coordinación 200; ventas, diseño y operación 403. | administracion → 200 | ✅ Aprobada | 0.01 s |
| CP-IND-04 | Solo coordinación y administración ven los indicadores | GET /api/indicadores con cada perfil. | administración y coordinación 200; ventas, diseño y operación 403. | coordinacion → 200 | ✅ Aprobada | 0.01 s |
| CP-IND-04 | Solo coordinación y administración ven los indicadores | GET /api/indicadores con cada perfil. | administración y coordinación 200; ventas, diseño y operación 403. | ventas → 403 | ✅ Aprobada | 0.00 s |
| CP-IND-04 | Solo coordinación y administración ven los indicadores | GET /api/indicadores con cada perfil. | administración y coordinación 200; ventas, diseño y operación 403. | diseno → 403 | ✅ Aprobada | 0.00 s |
| CP-IND-04 | Solo coordinación y administración ven los indicadores | GET /api/indicadores con cada perfil. | administración y coordinación 200; ventas, diseño y operación 403. | operacion → 403 | ✅ Aprobada | 0.00 s |
| CP-IND-05 | El historial de demostración respeta las reglas del negocio | consulta directa a las órdenes OT-2026-00xx generadas por database/demo/historico.sql. | 0 etapas iniciadas antes de terminar la anterior; 0 órdenes cerradas con etapas sin completar; 0 registros que superen la cantidad; 0 pausas sin motivo. | 46 órdenes; fuera de orden 0, incompletas 0, excedidas 0, pausas sin motivo 0 | ✅ Aprobada | 0.01 s |

## CP-PRI · Protección de datos personales (Ley 21.719)

| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---|---:|
| CP-PRI-01 | Administración exporta los datos personales de una persona | GET /api/admin/usuarios/{id}/datos de lmunoz como admin. | 200 como archivo JSON adjunto con cuenta, accesos y actividad; sin hash de contraseña ni tokens; queda en la bitácora. | 200 adjunto; 73 cambios de etapa, 32 registros de producción, 11 accesos; sin hash ni tokens; bitácora 1 | ✅ Aprobada | 0.01 s |
| CP-PRI-02 | Solo administración exporta datos personales | GET /api/admin/usuarios/1/datos con coordinación, ventas y operación. | 403 en los tres casos. | coordinacion → 403 | ✅ Aprobada | 0.00 s |
| CP-PRI-02 | Solo administración exporta datos personales | GET /api/admin/usuarios/1/datos con coordinación, ventas y operación. | 403 en los tres casos. | ventas → 403 | ✅ Aprobada | 0.00 s |
| CP-PRI-02 | Solo administración exporta datos personales | GET /api/admin/usuarios/1/datos con coordinación, ventas y operación. | 403 en los tres casos. | lmunoz → 403 | ✅ Aprobada | 0.00 s |

## CP-E2E · Interfaz con navegador real

- **Fecha:** 2026-12-03T22:39:42-03:00 · **Navegador:** Chromium (Playwright); viewport móvil 390x844 y escritorio 1366x900
- **Comando:** `uv run --script scripts/prueba_e2e.py` (con `scripts/servidor_local.py --reiniciar` en marcha)
- **Resultado:** 16/16 pasos aprobados · errores de JavaScript: 0

| ID | Caso | Resultado esperado | Resultado obtenido | Estado | Tiempo |
|---|---|---|---|---|---:|
| CP-E2E-01 | Ingreso con contraseña incorrecta | Mensaje genérico, sin ingresar | mensaje genérico visible; permanece en la pantalla de acceso | ✅ Aprobada | 1.70 s |
| CP-E2E-10 | Operario registra unidades buenas y merma | Avance actualizado; merma exige explicación | 35→45 de 60 buenas; merma sin explicación bloqueada; con explicación registrada (3 merma) | ✅ Aprobada | 4.72 s |
| CP-E2E-13 | Operario ve la imagen del diseño en su tarjeta | Miniatura cargada y ampliable | miniatura del diseño aprobado cargada (960 px de ancho); al tocarla se abre en grande | ✅ Aprobada | 2.88 s |
| CP-E2E-14 | Operario ve el diseño aplicado al producto en 3D | Modelo cargado, arte aplicado y color de tela cambiable | polera 3D cargada con el arte 'arte_escudo_v2.png' aplicado; tela cambiada a blanco (RGB lineal 0.89 0.88 0.84) | ✅ Aprobada | 10.60 s |
| CP-E2E-02 | Operario completa su etapa desde el teléfono | Aviso con la siguiente actividad | aviso: Listo. Sigue: Revisar calidad y cortar hilos | ✅ Aprobada | 4.31 s |
| CP-E2E-03 | Operario reanuda y detiene con motivo | Motivo obligatorio y visible | reanudó; detener sin motivo bloqueado; con tipo y motivo queda visible en la tarjeta | ✅ Aprobada | 4.93 s |
| CP-E2E-11 | Operaria toma trabajo sin responsable de su área | La etapa pasa a su nombre | la operaria tomó la etapa sin responsable de su área; pasó a su lista de trabajo actual | ✅ Aprobada | 4.06 s |
| CP-E2E-04 | Etapa bloqueada por diseño pendiente | Botón Iniciar deshabilitado | botón Iniciar deshabilitado con aviso de diseño no aprobado | ✅ Aprobada | 1.85 s |
| CP-E2E-05 | Diseño aprueba, se recibe el material y producción se desbloquea | El operario puede iniciar | diseño aprobado; material marcado disponible; el operario de sublimación inició la etapa | ✅ Aprobada | 11.27 s |
| CP-E2E-06 | Ventas registra una orden con el formulario | Orden con ruta de 4 etapas | OT-2026-0200 creada (código normalizado) con 4 etapas; se abrió su detalle | ✅ Aprobada | 3.52 s |
| CP-E2E-07 | Coordinación filtra detenidas y ve el historial | 1 orden; motivo en historial | filtro 'Detenida' → 1 orden; su historial muestra el motivo y el actor | ✅ Aprobada | 4.01 s |
| CP-E2E-08 | Navegación a sección no permitida | Mensaje de permiso | operación no accede a Administración | ✅ Aprobada | 2.26 s |
| CP-E2E-09 | Cada indicador del tablero filtra lo que cuenta | N.º del indicador = filas mostradas | En proceso 1=1; Detenidas 1=1; Por iniciar 4=4; Diseño por resolver 3=3; Atrasadas 0=0; Urgentes 2=2; Listas para entregar 1=1 | ✅ Aprobada | 10.72 s |
| CP-E2E-12 | Coordinación registra la entrega de una orden lista | Orden entregada con fecha y autor | orden lista → entregada; queda el registro de fecha y autor; sale del tablero | ✅ Aprobada | 6.52 s |
| CP-E2E-15 | Coordinación revisa los indicadores del taller | Cifras, 4 gráficos con detalle y tabla equivalente | 4 cifras y 4 gráficos; cumplimiento 79,5%; 8 áreas = 8 filas de la tabla; detalle al pasar el mouse; hallazgo: Confección es donde más se demora un trabajo: | ✅ Aprobada | 4.77 s |
| CP-E2E-16 | Aviso de privacidad y exportación de datos personales | Aviso público; archivo JSON sin contraseña | aviso visible sin sesión (6 secciones); admin descarga datos-lmunoz.json con 68 cambios de etapa y sin hash de contraseña | ✅ Aprobada | 5.11 s |
