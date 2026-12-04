# Resultados, discrepancias y recomendaciones

## 1. Comparación global: esperado vs obtenido

| Criterio de aceptación (plan §8) | Esperado | Obtenido (última ejecución) | Cumple |
|---|---|---|:-:|
| Casos automatizados | 100 % aprobados | 140/140 aprobados (0 advertencias; las de obsolescencia se tratan como error) | ✅ |
| Matriz de permisos | 0 operaciones fuera de atribución | 9/9 combinaciones con el código esperado; 403 en todas las no permitidas | ✅ |
| Concurrencia (10 inicios simultáneos de la misma etapa) | 1 aceptado, 9 rechazados, 1 evento | 200 ×1, 409 ×9, 1 evento en historial | ✅ |
| Estrés de lectura (20 usuarios, 400 solicitudes) | 100 % OK; p95 < 1 s | 400/400 OK; p50 ≈ 60 ms; p95 ≈ 81 ms; ≈ 320 solicitudes/s | ✅ |
| Estrés de escritura (100 órdenes en paralelo) | 100 % creadas; p95 < 2 s | 100/100; p95 ≈ 41 ms | ✅ |
| Volumen (5.000 órdenes / 20.000 etapas) | < 1,5 s por consulta | búsqueda 11 ms · filtro 92 ms · indicadores 89 ms · detalle 8 ms | ✅ |
| Interfaz E2E (navegador real) | 24/24 pasos en cada navegador; 0 errores JS ni bloqueos de CSP | Chromium 24/24 y Firefox 24/24, 0 errores JS ni bloqueos de CSP; WebKit en GitHub en cada cambio | ✅ |
| HTTPS local (Caddy) | HSTS, redirección, cookie `Secure`, IP real | HTTP/2 con HSTS; 80 → 308; cookie `Secure`; `X-Forwarded-For` falsificado ignorado (tras corregir MEJ-01) | ✅ |
| Indicadores tras etapas en paralelo (migración 008) | Mismas cifras con rutas secuenciales | 81,4 % a tiempo, 4,6 días, 2,5 % merma, 27 detenciones y Confección 15,5 h de espera: idénticas a 1.1.0 | ✅ |
| Indicadores consistentes | Series de cada gráfico = cifras del resumen | entregas, merma y detenciones cuadran (CP-IND-02) | ✅ |
| Dependencias | 0 vulnerabilidades conocidas | 0 en 27 paquetes (`pip-audit`), tras corregir AUD-07 | ✅ |
| Escaneo OWASP ZAP | 0 fallos | 0 fallos, 65 controles aprobados, 3 avisos informativos | ✅ |

Las cifras de rendimiento varían levemente entre ejecuciones; el valor vigente está en [REGISTRO_PRUEBAS.md](REGISTRO_PRUEBAS.md). Se midieron en un equipo de desarrollo con servidor y cliente en la misma máquina, sin latencia de red: sirven para detectar consultas lentas, **no** como capacidad garantizada del servidor de producción.

## 2. Discrepancias detectadas y su tratamiento

Durante el desarrollo y la ejecución de pruebas, el resultado obtenido difirió del esperado en los casos siguientes. Cada uno se corrigió y quedó cubierto por una prueba que hoy pasa.

| ID | Detectada en | Esperado | Obtenido | Causa | Corrección | Verificación |
|---|---|---|---|---|---|---|
| DISC-01 | Primer ingreso automatizado | HTTP 200 | **HTTP 500** `invalid input syntax for type inet` | Se guardaba el host del cliente en una columna `inet` sin validar; algunos clientes (proxy, cliente de pruebas) no entregan una IP. | `ip_cliente()` valida con `ipaddress` y guarda `NULL` si no es IP. | CP-AUT-01…08 |
| DISC-02 | Puesta en marcha local | Servidor iniciado | `pg_ctl` falla: `invalid argument "integrado/Eva"` | La ruta de la carpeta del proyecto contenía espacios y pgserver no los escapa. | Datos locales en `~/.local/share/kotoduo/pgdata` (configurable) y validación con mensaje claro. | Arranque de `servidor_local.py` |
| DISC-03 | Revisión de capturas de la vista del operario | "Tiene N trabajos para hacer ahora" = trabajos que realmente puede iniciar | Contaba también etapas bloqueadas por diseño; el botón "Iniciar" bloqueado se veía activo (negro). | El conteo usaba "etapa actual" sin considerar el diseño; el estilo `.primario` anulaba el de deshabilitado. | Conteo solo de etapas accionables + línea "N más esperan aprobación de diseño"; estilo gris para botones primarios deshabilitados; aviso a ancho completo. | CP-E2E-04, captura `03_operario_detenida_movil.png` |
| DISC-04 | CP-FUN-01 | Código "flujo-01" aceptado y normalizado a "FLUJO-01" | **HTTP 422** (patrón no coincide) | Pydantic valida el `pattern` **antes** de aplicar `to_upper`. | `BeforeValidator` que normaliza (trim + mayúsculas) antes de validar. | CP-FUN-01, CP-BOR-02, CP-E2E-06 |
| DISC-05 | CP-BD-06 | Todas las claves foráneas indexadas | `usuarios.rol_id` sin índice | Omisión heredada de la migración 001. | Migración `005_indice_rol_usuarios.sql` (sin editar la 001). | CP-BD-06 |
| DISC-06 | Reinicio antes de la prueba E2E | `--reiniciar` recrea la base | Conexión rechazada: socket inexistente | pgserver guarda en caché la instancia ya detenida y la devuelve tras borrar el directorio. | Detener con `pg_ctl` y borrar los datos antes de crear la instancia. | Ejecución de `prueba_e2e.py` |
| DISC-07 | Prueba del visor 3D | El arte aprobado se ve sobre la prenda | Prenda sin estampado; en consola, WebAssembly y una hoja de estilos bloqueados por la CSP | model-viewer inicializa el decodificador de mallas de three.js (WebAssembly) al cargar e inserta una hoja de estilos propia; la CSP `script-src 'self'` lo impedía. | CSP con `'wasm-unsafe-eval'` (no habilita eval de JavaScript) y el hash de esa hoja exacta. La prueba E2E ahora falla ante cualquier bloqueo de CSP. | CP-E2E-14, CP-SEG-02 |
| DISC-08 | Revisión visual del visor 3D | Polera azul marino | Se veía celeste | Los colores del modelo se escribieron en sRGB, pero glTF los interpreta en espacio lineal. | Conversión sRGB → lineal en `scripts/modelos_3d.py`. | Captura del visor; CP-E2E-14 |

### Hallazgos de la auditoría interna (26-nov-2026)

Revisión del proyecto completo después de tener todas las pruebas en verde, verificando cada sospecha contra el servidor en marcha.

| ID | Esperado | Obtenido | Causa | Corrección | Verificación |
|---|---|---|---|---|---|
| AUD-01 | Cuerpos > 64 KB rechazados con 413 | Un cuerpo de 2 MB con `Transfer-Encoding: chunked` se leía y procesaba completo | El límite solo revisaba la cabecera `Content-Length`, que una solicitud *chunked* no envía. | Middleware ASGI `LimiteCuerpo` que cuenta los bytes recibidos y responde 413 al superar el límite. | CP-SEG-08 y prueba manual con `curl` |
| AUD-02 | Al pulsar un indicador del tablero se ven tantas órdenes como indica | "Por iniciar" 3 → mostraba 2; "Diseño por resolver" 3 → 1; "Atrasadas" no filtraba | Los indicadores contaban varios estados y el filtro aplicaba uno solo. | La API acepta varios valores de `estado`/`diseno` y `atrasadas`; cada indicador usa exactamente su criterio. | CP-FUN-17, CP-E2E-09 |
| AUD-03 | Operación no ve la bitácora administrativa | La API la entregaba a todos los perfiles (solo la interfaz la ocultaba) | El control estaba únicamente en el cliente. | Filtrado en el servidor según el perfil. | CP-SEG-09 |
| AUD-04 | "Atrasada" según la fecha de Chile | Después de las 21:00 el navegador usaba el día siguiente (UTC); el PostgreSQL de Docker corría en UTC | `toISOString()` entrega la fecha UTC; la imagen de PostgreSQL usa UTC por defecto. | Fecha local en el navegador; `timezone=America/Santiago` en Compose y en la imagen. | Revisión de código y configuración |
| AUD-05 | `docker compose up --build` construye la imagen | Muy probablemente fallaría: `uv.lock` (revisión 3, uv 0.12) instalado con uv 0.7.8 y `--frozen` | Versión de uv de la imagen anterior al formato del lockfile. | `requirements.txt` exportado del lockfile e instalado con pip; verificado en un entorno limpio. | Instalación limpia + importación de la app |
| AUD-06 | Tablas de sesiones e intentos acotadas | Solo se borraban las sesiones vencidas del usuario que ingresaba | Falta de mantención global. | En cada ingreso se borran todas las sesiones vencidas y los intentos de más de 30 días. | Revisión de código |

### Hallazgos de mantención (03-dic-2026)

Primera aplicación del [plan de mantención](PLAN_MANTENCION.md): auditoría de dependencias, escaneo de seguridad y pruebas después de agregar los indicadores.

| ID | Esperado | Obtenido | Causa | Corrección | Verificación |
|---|---|---|---|---|---|
| AUD-07 | 0 vulnerabilidades conocidas en las dependencias | `pip-audit`: Starlette 0.46.2 con 7 avisos publicados (PYSEC-2026-161, -248, -249, -1941, -1942, -2280, -2281) | FastAPI 0.115.12 fijaba una versión antigua de Starlette. | FastAPI 0.165.1 (Starlette 1.10.0); `requirements.txt` regenerado desde `uv.lock`; Dependabot semanal para que no vuelva a pasar. | `pip-audit` sin hallazgos; 118/118 y 16/16 |
| AUD-08 | Escaneo OWASP ZAP sin observaciones de configuración | Aviso "Cross-Origin-Embedder-Policy ausente" en 7 respuestas | Faltaban las cabeceras de aislamiento entre orígenes. | `Cross-Origin-Embedder-Policy: require-corp` y `Cross-Origin-Resource-Policy: same-origin` (salvo `/api/docs`, que usa recursos externos). | CP-SEG-03; nuevo escaneo sin el aviso; vista 3D funcionando (CP-E2E-14) |
| AUD-09 | Al tomar un trabajo libre aparece "… quedó a su nombre" | Con la base recién creada, el aviso no aparecía y la acción quedaba a medias (2 de 3 ejecuciones) | La animación de salida de la tarjeta se cruzaba con la de entrada y Motion no avisaba que había terminado; la acción esperaba esa animación. | Toda animación tiene un plazo máximo: nunca bloquea una acción. | CP-E2E-11 aprobado en ejecuciones repetidas |

### Hallazgos de la versión 1.2.0 (04-dic-2026)

| ID | Esperado | Obtenido | Causa | Corrección | Verificación |
|---|---|---|---|---|---|
| MEJ-01 | `https://<IP>` responde con el certificado de la autoridad local | `tlsv1 alert internal error` al entrar por IP (por nombre funcionaba) | Al entrar por IP el navegador no envía el nombre del sitio (SNI) y Caddy no sabía qué certificado entregar. | Opción global `default_sni` con la variable `SNI`, que `https_local.sh` completa con la IP. | curl a `https://127.0.0.1` con HTTP/2 y HSTS |
| MEJ-02 | Al ingresar, la campana muestra los avisos nuevos | Campana vacía hasta un minuto después de ingresar | La consulta periódica empezaba en la pantalla de acceso, sin sesión, y no se repetía al ingresar. | Se consulta apenas hay sesión, evitando consultas simultáneas. | CP-E2E-19 |
| MEJ-03 | La suite corre sin advertencias | Advertencias de obsolescencia de `httpx` y de los WebSockets de uvicorn | Dependencias que anuncian cambios incompatibles. | `httpx2`, uvicorn con `ws="none"` y `filterwarnings = error::DeprecationWarning`. | 137 pruebas, 0 advertencias |
| MEJ-04 | Una ruta `/api/ordenes/plantilla.csv` | Respondía 422 («plantilla.csv» no es un número) | La ruta `/api/ordenes/{orden_id}` se registraba antes y la capturaba. | El módulo de importación se registra primero. | CP-MEJ-09 |

### Errores en las propias pruebas (no en el sistema)

Para ser transparentes, también se registraron fallos cuyo origen era la prueba y no la aplicación. Se corrigió la prueba solo después de confirmar que el sistema se comportaba bien:

| Prueba | Fallo | Análisis | Ajuste |
|---|---|---|---|
| CP-NEG-01 | Imagen de prueba rechazada con 415 al pasar a 1.2.0 | La prueba usaba un PNG falso (solo la firma de 8 bytes); ahora las imágenes se decodifican de verdad, así que el rechazo era correcto. | La prueba genera un PNG real con Pillow y además verifica la huella del archivo guardado. |
| CP-E2E-20 | Esperaba 2 filas y contó 4 | La tabla de vista previa de la importación seguía dentro del diálogo ya cerrado y el selector la contaba; en pantalla había 2. | El selector se limita a la vista principal (`#vista`). |
| CP-MEJ-16 | Esperaba «60,0 %» y la tabla decía «60 %» | Mismo valor, distinto formato. | La prueba formatea igual que el informe. |
| CP-FUN-10 | Esperaba 11 eventos y obtuvo 10 | Conteo mal hecho: etapa 1 = 4 eventos (iniciar, detener, reanudar, completar) + 3 etapas × 2 = **10**. El sistema estaba bien. | Esperado corregido a 10. |
| CP-SEG-02 | Encontró la palabra "innerHTML" en `app.js` | Aparecía en un **comentario** que dice "nunca innerHTML"; no había uso. | La prueba busca usos reales (`.innerHTML =`, `eval(`, `document.write(`). |
| CP-PRO-04 | Esperaba 409 (etapa no en proceso) y obtuvo 403 | La etapa pendiente estaba asignada a otra persona: el sistema aplicó primero, y bien, la regla de asignación. | La prueba usa coordinación para aislar la regla de estado. |
| CP-E2E-10 | No apareció el error de merma | El selector "Sumar 1" coincidía también con "Sumar 10" (comparación por subcadena); la prueba sumó buenas en vez de merma. | Coincidencia exacta del nombre del botón. |
| CP-E2E-04/05 | Selector ambiguo (3 tarjetas) | La operaria tiene 3 etapas de la misma orden; el sistema mostraba correctamente la actual y las próximas. | Selector de la tarjeta actual. |
| CP-NEG-01…03 | Esperaba 201 al crear la orden de prueba y obtuvo 403 | La prueba creaba la ruta con la cuenta de ventas, que (correctamente) no planifica etapas. | La orden de prueba la crea coordinación; ventas solo registra el diseño. |
| CP-E2E-09 | Indicador "Detenidas" leído como 0 y sin filas vacías | La prueba leía el número mientras la animación de los indicadores contaba desde 0. El valor real (1) y el filtro estaban bien. | La prueba lee el valor final del atributo `data-contar`. |
| CP-E2E-05/07 | Casilla de material e historial no visibles | Con las pestañas del detalle, materiales e historial están en sus propias pestañas. | La prueba abre la pestaña correspondiente, como lo haría un usuario. |
| CP-E2E-05 | Tiempo agotado al buscar el botón "Aprobar" | Tras el rediseño, las tarjetas de la mesa de diseño cambiaron de clase (`trabajo` → `pieza-diseno`); el botón existía y funcionaba. | La prueba usa el selector de la nueva tarjeta. |
| CP-E2E-07 | No encontró el motivo "Lona dañada" | La prueba leía la primera línea de tiempo de la página, que ahora es la de **Notas** (nueva sección sobre el historial). El motivo sí estaba en el historial. | La prueba busca la tarjeta "Historial de avance" por su título. |

## 3. Análisis de resultados

- **Necesidad central del negocio:** en todas las rutas probadas, al completar una etapa el sistema informa la actividad y el área siguientes (CP-FUN-07, 09; CP-E2E-02). El trabajador no necesita preguntar a la encargada.
- **Aceptación de diseño:** antes del diseño era solo un antecedente; ahora es una regla que se cumple en la BD: sin aprobación no se inicia producción (CP-FUN-03, CP-E2E-04), y una vez iniciada la producción el diseño no cambia (CP-FUN-10).
- **Trazabilidad:** cada cambio de estado deja actor, fecha y motivo; el historial no se puede alterar ni con la cuenta propietaria (CP-BD-02).
- **Defensa en profundidad:** las reglas críticas se validan en tres capas (interfaz, API y BD). Las pruebas CP-BD-01/03/05 demuestran que aunque se omitiera la API, la BD rechaza los datos o acciones inválidos.
- **Lógica completa de la operación:** el operario ve la imagen del diseño aprobado en su tarjeta (CP-E2E-13), toma trabajo libre de su área sin esperar a coordinación (CP-NEG-04, CP-E2E-11) y no puede iniciar si faltan materiales (CP-NEG-13). La orden termina con un cierre explícito —entrega o anulación con motivo— que la deja inalterable (CP-NEG-08 a 10).
- **Indicadores de gestión:** con el historial de demostración (sintético, 13 semanas), el sistema muestra que Confección es el área donde más se demora un trabajo y que cerca de la mitad de ese tiempo es **espera antes de comenzar**, no trabajo; la principal causa de detención es la falta de insumos. Con datos reales, estas son las preguntas que la encargada podrá responder sin planillas (CP-IND-01, CP-E2E-15).
- **Rendimiento:** con 25 veces más órdenes de las que maneja hoy un taller de este tamaño, las consultas siguen por debajo de 100 ms.

## 4. Recomendaciones

| Prioridad | Recomendación | Origen |
|---|---|---|
| Alta | **Validar con la contraparte** las rutas modelo (migración 004) y quién aprueba el diseño; hoy son propuestas basadas en los antecedentes. | Preguntas pendientes del levantamiento |
| Alta | **Ejecutar el piloto** de cuatro semanas (dos de línea base, dos con 2–3 operarios) según [PILOTO.md](PILOTO.md) y decidir con `scripts/comparar_piloto.py` y la encuesta. | Criterio de éxito: autonomía de los trabajadores |
| Alta | **Dominio propio** (p. ej. `taller.kotoduo.cl`) para HTTPS con Let's Encrypt: los teléfonos dejan de necesitar el certificado local. | SEGURIDAD.md |
| ✅ Hecho (1.2.0) | HTTPS en la red del taller con Caddy y autoridad local. | Recomendación anterior |
| ✅ Hecho (1.2.0) | Importador de la planilla (CSV) con revisión fila por fila y las mismas validaciones de la API. | Antecedentes: reemplazo del Excel |
| ✅ Hecho (1.2.0) | Avisos en la app y notificaciones del teléfono (etapa disponible, detención, diseño, orden lista). | Reducir la dependencia de la presencia física |
| Media | Avisos también por correo o WhatsApp Business para quien no tiene la app abierta ni instalada. | Complemento de los avisos |
| ✅ Hecho (1.1.0) | Reportes: tiempo por área, merma por área, entregas a tiempo y detenciones por tipo → vista **Indicadores**. | Datos ya disponibles |
| ✅ Hecho (1.2.0) | Tipos de trabajo y rutas modelo desde Administración. | Requisito inicial: plantillas configurables |
| ✅ Hecho (1.2.0) | Hoja de trabajo imprimible con código QR. | Ahorro de digitación |
| Baja | Código de orden sugerido y duplicar una orden repetida. | Ahorro de digitación |
| ✅ Hecho (1.1.0) | Integración continua: pruebas y construcción de la imagen Docker en cada *push* (GitHub Actions) y Dependabot semanal. | Las discrepancias DISC-01/04 se detectaron gracias a pruebas automáticas |
| ✅ Hecho (1.2.0) | Etapas en paralelo y traspaso parcial de unidades. | Recomendación anterior |
| ✅ Hecho (1.2.0) | Pruebas E2E en Firefox y WebKit (Safari) además de Chromium. | Exclusión anterior del plan |
| Baja | Volver a subir las versiones de diseño vigentes que vengan de fotos (las anteriores a 1.2.0 conservan sus metadatos). | SEGURIDAD.md |
