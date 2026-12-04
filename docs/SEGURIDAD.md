# Seguridad

Controles implementados, la amenaza que mitigan y la prueba que los verifica. Referencias: OWASP Top 10 (2021), OWASP ASVS 4.0, Ley 19.628 y Ley 21.719 (protección de datos personales), Ley 21.459 (delitos informáticos).

| # | Control | Amenaza (OWASP) | Dónde | Prueba |
|---|---|---|---|---|
| 1 | Contraseñas con **Argon2id** (RFC 9106) y rehash automático. Mínimo 10 caracteres. | A02 Fallas criptográficas · robo de BD | `app/security.py` | CP-AUT-04, CP-AUT-08 |
| 2 | **Sesión de servidor** con token aleatorio de 256 bits; cookie `HttpOnly`, `SameSite=Strict`, `Secure` (con HTTPS); en BD solo el SHA-256 del token. Revocable al cerrar sesión, al cambiar contraseña, perfil o estado. | A07 Fallas de identificación · robo de sesión | `security.py`, tabla `sesiones` | CP-AUT-01, 04, 05, 06, 07 |
| 3 | **Token CSRF** por sesión exigido en toda escritura (comparación en tiempo constante). | A01 · falsificación de solicitudes | `usuario_actual()` | CP-AUZ-03 |
| 4 | **Bloqueo por fuerza bruta sin bloquear a terceros:** 5 fallos de una cuenta **desde un mismo equipo** o 30 desde una IP en 15 min → 429 con `Retry-After`. Ante fallos de una cuenta desde muchos equipos (≥ 10), **demora creciente** (15 s, 30 s, 60 s… hasta 15 min) en vez de bloqueo: un compañero no puede dejar a otro sin acceso a propósito. | A07 · fuerza bruta y denegación de servicio | `segundos_de_espera()`, tabla `intentos_acceso` | CP-AUT-03, CP-MEJ-12, CP-MEJ-13 |
| 5 | **Mensaje único** y verificación contra hash ficticio cuando la cuenta no existe (no se puede enumerar usuarios). | A07 | `routers/auth.py` | CP-AUT-02 |
| 6 | **Autorización en el servidor** por perfil (`requiere(...)`) **y de nuevo en la BD** (funciones validan rol y asignación). | A01 Control de acceso roto | routers + funciones PL/pgSQL | CP-AUZ-01 (matriz de 9 casos), 02, 04, 05, 06 |
| 7 | **Mínimo privilegio en la BD:** la API usa `kotoduo_app`; no puede cambiar estados, insertar historial ni aprobar diseños directamente. | A01 / A04 Diseño inseguro | migración 003 | CP-BD-01, 02, 03 |
| 8 | **Historial y auditoría inalterables** (triggers que impiden UPDATE/DELETE incluso al propietario). | Repudio / manipulación de evidencia | migración 002 | CP-BD-02 |
| 9 | **SQL 100 % parametrizado**; columnas dinámicas solo desde listas blancas; comodines de búsqueda escapados. | A03 Inyección | routers | CP-SEG-01 |
| 10 | **Sin innerHTML:** toda la interfaz se construye con `textContent`; **CSP** `script-src 'self'` sin `unsafe-inline` ni `unsafe-eval`. El visor 3D solo agrega `'wasm-unsafe-eval'` (compilar WebAssembly, no ejecutar texto como JavaScript) y el hash de la única hoja de estilos fija de model-viewer; las librerías se sirven desde la propia app, sin CDN. | A03 XSS | `static/app.js`, `main.py` | CP-SEG-02 · CP-E2E-14 (falla ante cualquier bloqueo de CSP) |
| 11 | **Validación estricta de entrada** (Pydantic): tipos, longitudes, patrones, rangos, campos no previstos rechazados (`extra=forbid`); la BD repite las reglas con CHECK. | A03 / A04 | `modelos.py`, CHECK | CP-BOR-01 (16 casos), CP-BD-05 |
| 12 | **Cabeceras:** CSP con `frame-ancestors 'none'`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, HSTS con HTTPS, `Cache-Control: no-store` en la API. | A05 Configuración insegura · clickjacking | middleware `main.py` | CP-SEG-03 |
| 13 | **Límite de tamaño** de solicitud (64 KB), contando los bytes recibidos (también con `Transfer-Encoding: chunked`), y `statement_timeout` de 5 s. | Denegación de servicio | `LimiteCuerpo` en `main.py`, pool | CP-SEG-04, CP-SEG-08 |
| 14 | **Errores sin detalles internos:** se traducen a mensajes en español sin SQL, nombres de restricciones ni trazas. | A05 / A09 | `exception_handler` | CP-SEG-05 |
| 15a | **Bitácora administrativa** solo para coordinación y administración, filtrada en el servidor. | A01 | `routers/ordenes.py` | CP-SEG-09 |
| 15 | **Minimización de datos:** sin contactos de clientes ni montos (alcance acordado); hashes nunca salen de la BD. | Privacidad (Ley 19.628) | modelo, respuestas | CP-SEG-06 |
| 16 | **Concurrencia segura:** bloqueo de fila por orden; dos personas no pueden iniciar la misma etapa. | Integridad | `cambiar_estado_etapa` | CP-CON-01 |
| 18 | **Archivos de diseño:** solo PNG, JPEG, WebP y PDF, verificados por la **firma de sus bytes** (no por la extensión ni el tipo declarado; SVG/HTML rechazados); 5 MB máx. (límite ampliado solo en esa ruta); nombre saneado; se sirven solo a usuarios autenticados con su tipo real, `nosniff` y `Content-Security-Policy: sandbox`; los PDF se descargan; SHA-256 en BD y archivo inmodificable tras la revisión. | A03 XSS por archivo · A04 · integridad | `routers/operacion.py`, migración 007 | CP-NEG-01, 02, 03, 16 |
| 19 | **Orden cerrada inmutable:** ni la API ni la cuenta de la app pueden reabrir, editar ni avanzar una orden entregada o anulada (columna de cierre no concedida + triggers). | Integridad · repudio | migración 007 | CP-NEG-09, 10 |
| 20 | **Toma de trabajo atómica:** un `UPDATE` condicional asigna la etapa solo si sigue sin responsable y es del área del operario. | Integridad / concurrencia | `tomar_etapa` | CP-NEG-04, 05 |
| 17 | **Contenedor sin root**, BD publicada solo en `127.0.0.1`, secretos fuera del repositorio (`.env`). | A05 | `Dockerfile`, `compose.yaml` | revisión de configuración |
| 21 | **Datos personales (Ley 21.719):** aviso de privacidad público; plazos de conservación (sesiones 10 h, intentos de acceso 30 días); exportación de los datos de una persona solo por administración, sin hash ni tokens y registrada en la bitácora. | Privacidad · derecho de acceso y portabilidad | `routers/admin.py`, `#/privacidad` | CP-PRI-01, 02 · CP-E2E-16 |
| 22 | **Indicadores solo para coordinación y administración**, filtrados en el servidor. | A01 | `routers/indicadores.py` | CP-IND-04 |
| 23 | **Aislamiento entre orígenes:** `Cross-Origin-Embedder-Policy: require-corp` y `Cross-Origin-Resource-Policy: same-origin`. | A05 · fuga de recursos entre sitios | `main.py` | CP-SEG-03 · escaneo ZAP |
| 25 | **Imágenes saneadas al subirlas:** se decodifican y se vuelven a codificar con Pillow, eliminando EXIF (GPS, modelo del teléfono), XMP, comentarios y datos añadidos; se rechazan imágenes de más de 40 megapíxeles antes de decodificarlas (bombas de descompresión). El taller recibe una copia de 1200 px; el original queda para diseño, ventas, coordinación y administración. | Privacidad · denegación de servicio · protección del trabajo del cliente (Ley 17.336) | `app/imagenes.py`, migración 008 | CP-MEJ-01, CP-MEJ-02 |
| 26 | **HTTPS en la red del taller** con Caddy (autoridad local o Let's Encrypt): HTTP/2, redirección 80→443, HSTS, cookie `Secure`; la API solo escucha en `127.0.0.1` y confía en `X-Forwarded-For` únicamente desde la IP fija de Caddy, así la bitácora y el bloqueo usan la IP real y una cabecera falsificada se ignora. Sin compresión HTTP (BREACH). | A02 · A05 · intercepción en el Wi-Fi | `deploy/Caddyfile`, `compose.yaml`, `scripts/https_local.sh` | verificado con curl (sección siguiente) |
| 27 | **Service worker que no guarda datos:** las respuestas de la API nunca se guardan en caché; solo la interfaz. CSP `worker-src 'self'` y `manifest-src 'self'`; el worker se sirve sin caché y con la versión de la app. | Privacidad en teléfonos compartidos · A05 | `app/static/sw.js`, `main.py` | CP-MEJ-14, CP-E2E-24 |
| 28 | **Importación todo o nada:** la planilla se valida con las mismas reglas que una orden en pantalla, se limita a 1 MB y 500 órdenes, y se guarda en una sola transacción registrada en la bitácora. Solo ventas, coordinación y administración. | A04 · integridad | `routers/importacion.py` | CP-MEJ-08, CP-MEJ-09 |
| 29 | **Rutas modelo solo por administración**; las órdenes existentes no cambian al editar un tipo. La forma de avance (paralelo, traspaso) no se puede cambiar en una etapa iniciada y la base de datos impide producir más de lo recibido. | A01 · integridad | `routers/admin.py`, migración 008 | CP-MEJ-04 a 07 |
| 24 | **Dependencias sin vulnerabilidades conocidas:** auditoría con `pip-audit`, Dependabot semanal e integración continua que no deja pasar cambios en rojo. | A06 Componentes vulnerables | `.github/` | `evidencia/seguridad/pip_audit.json` |

## Verificación externa

| Herramienta | Resultado | Evidencia |
|---|---|---|
| **OWASP ZAP** (escaneo pasivo `zap-baseline` sobre la imagen Docker 1.1.0) | 0 fallos, 65 controles aprobados, 3 avisos informativos: "comentario sospechoso" (falso positivo: la palabra española *todo* en "todo dato se inserta con textContent"), "contenido no almacenable en caché" (intencional: así cada teléfono recibe la versión nueva al actualizar) y "aplicación web moderna" (informativo). | `evidencia/seguridad/zap_baseline.json` |
| **curl contra Caddy** (perfil `https`, autoridad local, 03-dic-2026) | `https://127.0.0.1` y `https://localhost` responden con HTTP/2 y `strict-transport-security: max-age=31536000`; `http://` → 308 a https; cookie `HttpOnly; Secure; SameSite=Strict`; un ingreso con `X-Forwarded-For: 6.6.6.6` queda registrado con la IP real del cliente; el puerto 8000 solo en `127.0.0.1`. | `scripts/https_local.sh` (comprobación incluida) |
| **pip-audit** (base de vulnerabilidades de PyPI/OSV) | Antes: Starlette 0.46.2 con 7 avisos publicados (AUD-07). Después de actualizar FastAPI a 0.165.1: 0 vulnerabilidades conocidas en las 27 dependencias. | `evidencia/seguridad/pip_audit.json` |

## Riesgos conocidos y pendientes

| Riesgo | Situación | Recomendación |
|---|---|---|
| ✅ Resuelto (1.2.0) · HTTP sin cifrar en la red local | HTTPS con Caddy y autoridad local (control 26). | Al tener dominio: `SITIO` y `TLS` con Let's Encrypt; los teléfonos dejan de necesitar el certificado local. |
| ✅ Resuelto (1.2.0) · Bloqueo por IP detrás de un proxy | Uvicorn confía en las cabeceras de reenvío solo desde la IP fija de Caddy (control 26). | — |
| ✅ Resuelto (1.2.0) · Metadatos EXIF en las imágenes | Se re-codifican al subirlas (control 25). Las imágenes subidas antes de 1.2.0 conservan sus metadatos. | Volver a subir las versiones de diseño vigentes que vengan de fotos de teléfono. |
| ✅ Resuelto (1.2.0) · Bloqueo de cuentas como denegación de servicio | Bloqueo por cuenta **y equipo** más demora creciente (control 4). | — |
| Archivos de diseño en la BD | Las imágenes se guardan en PostgreSQL (`bytea`), lo que agranda los respaldos. | Con volumen alto, moverlas a almacenamiento privado (S3) guardando en la BD solo la huella. |
| Autoridad local en los teléfonos | Mientras no haya dominio, cada teléfono confía en la autoridad local de Caddy; quien robe esa clave privada (volumen `caddy_data`) podría suplantar el servidor en la red del taller. | Proteger el equipo servidor; pasar a dominio con Let's Encrypt apenas sea posible. |
| Recuperación de contraseña | La realiza administración asignando una nueva. | Suficiente para el tamaño actual; evaluar autoservicio si crece el equipo. |
