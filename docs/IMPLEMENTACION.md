# Implementación y configuración del entorno

Guía para instalar Kotoduo desde cero, repetir la instalación y mantenerla.

## 1. Arquitectura de ejecución

```
 Teléfono / PC (navegador)
        │  HTTP(S) · cookie de sesión + token CSRF
        ▼
 ┌───────────────────────────┐        ┌────────────────────────────────┐
 │ api  (contenedor)         │  SQL   │ db  (contenedor postgres:16)   │
 │ uvicorn + FastAPI         │───────▶│ esquema kotoduo                │
 │ usuario de SO sin root    │ cuenta │ propietario: kotoduo           │
 │ sirve también /static     │ kotoduo│ app: kotoduo_app (mín. priv.)  │
 └───────────────────────────┘ _app   └────────────────────────────────┘
   puerto 8000 (red local)              puerto 5432 solo en 127.0.0.1
```

- La API **nunca** usa la cuenta propietaria del esquema; usa `kotoduo_app`, que no puede cambiar estados de etapas, insertar historial ni aprobar diseños directamente (solo mediante funciones auditadas).
- La base solo escucha en `127.0.0.1` del equipo anfitrión; los teléfonos solo llegan a la API.
- Con HTTPS (perfil `https` de Compose), **Caddy** recibe a los teléfonos en los puertos 80/443 y reenvía a la API, que entonces solo escucha en `127.0.0.1:8000` del equipo. La API confía en las cabeceras de reenvío únicamente desde la IP fija de Caddy (`172.30.70.10`).
- El despliegue en la nube previsto (Amazon RDS + EC2 detrás de HTTPS) usa la misma imagen y las mismas migraciones; solo cambia `DATABASE_URL` y `COOKIE_SECURE=true`.

## 2. Requisitos

| Opción | Requisitos |
|---|---|
| A · Docker | Docker Engine 24+ con Compose v2. En Linux, el usuario debe pertenecer al grupo `docker` o usar `sudo`. |
| B · Local | [uv](https://docs.astral.sh/uv/) 0.5+ (instala Python 3.12 y las dependencias). Linux o macOS. |
| Pruebas E2E/capturas | Chromium (variable `CHROMIUM` si no está en `~/.local/bin/chromium`). Para Firefox o WebKit: `uv run --with playwright==1.52.0 playwright install firefox webkit` y `NAVEGADOR=firefox`. En GitHub se prueban los tres en cada cambio. |

## 3. Instalación con Docker (opción A)

1. **Variables de entorno.**
   ```bash
   cp .env.example .env
   ```
   Completar en `.env`:

   | Variable | Uso | Ejemplo |
   |---|---|---|
   | `POSTGRES_PASSWORD` | Propietario del esquema (migraciones, respaldos). | cadena aleatoria larga |
   | `APP_DB_PASSWORD` | Cuenta `kotoduo_app` de la API. | otra cadena distinta |
   | `COOKIE_SECURE` | `false` en red local sin HTTPS; `true` detrás de HTTPS. | `false` |
   | `SESION_HORAS` | Duración de la sesión (un turno). | `10` |
   | `PUERTO` | Puerto publicado en el anfitrión. | `8000` |
   | `KOTODUO_DEMO_PASSWORD` | Contraseña común de las cuentas demo (opcional; por defecto `demo`). | `demo` |

   Generar contraseñas: `openssl rand -base64 24`.

2. **Construir e iniciar.**
   ```bash
   docker compose up -d --build
   docker compose ps          # db: healthy · api: healthy
   ```
   En el primer inicio, `database/init/00_inicializar.sh` aplica `database/migrations/*.sql` en orden y habilita `kotoduo_app` con `APP_DB_PASSWORD`.

3. **Cargar datos** (elegir uno):
   ```bash
   docker compose run --rm api python -m app.cli demo                                   # demostración
   docker compose exec -T db psql -U kotoduo -d kotoduo -v ON_ERROR_STOP=1 < database/demo/historico.sql  # historial para los indicadores (opcional)
   docker compose run --rm -it api python -m app.cli crear-admin --identificador admin --nombre "Administración"  # producción
   ```

4. **Verificar.**
   ```bash
   curl http://localhost:8000/api/salud      # {"estado":"ok","version":"1.2.0"}
   ```
   Abrir <http://localhost:8000> e ingresar. La documentación de la API está en <http://localhost:8000/api/docs>.

5. **Acceso desde teléfonos.** Conectar el teléfono a la misma red Wi-Fi, obtener la IP del equipo (`ip addr` / `ipconfig`) y abrir `http://<IP>:8000`. Si no carga, permitir el puerto 8000 en el cortafuegos del equipo. Para instalar la app y recibir notificaciones el teléfono exige HTTPS (paso 6).

6. **HTTPS en la red del taller (recomendado).** Con la IP fija del equipo:
   ```bash
   scripts/https_local.sh 192.168.1.50
   ```
   El script completa `.env` (`SITIO`, `SNI`, `TLS=internal`, `COOKIE_SECURE=true`, `API_HOST=127.0.0.1`, `URL_PUBLICA`), levanta Caddy con `docker compose --profile https up -d`, comprueba la conexión y exporta `kotoduo-autoridad-local.crt`. Ese certificado se instala **una vez** en cada teléfono:
   - Android: Ajustes → Seguridad → Cifrado y credenciales → Instalar un certificado → Certificado de CA.
   - iPhone: abrir el archivo, instalar el perfil en Ajustes y activar la confianza total en Ajustes → General → Información → Ajustes de confianza de certificados.

   Luego se entra con `https://192.168.1.50` (el puerto 80 redirige a https). La conexión lleva HSTS, la cookie de sesión sale solo por HTTPS y la IP real del teléfono queda en la bitácora.

   **Con dominio propio** (cuando el servidor tenga nombre público, p. ej. `taller.kotoduo.cl`): en `.env`, `SITIO=taller.kotoduo.cl`, `SNI=taller.kotoduo.cl`, `TLS=<correo de contacto>`, `URL_PUBLICA=https://taller.kotoduo.cl`, y abrir los puertos 80 y 443 del router hacia el equipo. Caddy obtiene y renueva solo el certificado de Let's Encrypt; los teléfonos no necesitan instalar nada.

### Operación habitual

| Tarea | Comando |
|---|---|
| Ver registros | `docker compose logs -f api` |
| Detener / iniciar | `docker compose stop` / `docker compose start` |
| Actualizar el código | `docker compose up -d --build api` |
| Cambiar dependencias | `uv add paquete` y luego `uv export --frozen --no-dev --no-hashes --no-emit-project -o requirements.txt` (la imagen instala desde `requirements.txt`) |
| Respaldo (comprobado, con retención de 30 días) | `scripts/respaldo.sh` → `respaldos/kotoduo-AAAAMMDD-HHMM.dump`; programarlo a diario con cron ([plan de mantención](PLAN_MANTENCION.md), sección 7) |
| Probar la restauración | `scripts/respaldo.sh verificar` (restaura el último respaldo en una base temporal y cuenta las órdenes) |
| Restaurar | `docker compose exec -T db pg_restore -U kotoduo -d kotoduo --clean < respaldo.dump` |
| Pasar a HTTPS / ver Caddy | `scripts/https_local.sh <IP>` / `docker compose --profile https logs -f caddy` |
| Nueva migración en una base existente | `docker compose exec -T db psql -U kotoduo -d kotoduo -v ON_ERROR_STOP=1 < database/migrations/00X_nombre.sql` |
| Borrar todo y partir de cero | `docker compose down -v` (elimina el volumen de datos) |

> Esta instalación se verifica en cada cambio en GitHub (`.github/workflows/pruebas.yml`: construye la imagen, levanta ambos contenedores y carga la demostración) y se probó completa el 03-dic-2026: construcción, migraciones, demostración, historial, respaldo y restauración (52 órdenes restauradas).

> Las migraciones se aplican automáticamente **solo** con un volumen vacío. En una base existente, cada migración nueva se aplica una vez, en orden, con el comando de la tabla.

**Actualizar de 1.1 a 1.2:** respaldo (`scripts/respaldo.sh`), luego
`docker compose exec -T db psql -U kotoduo -d kotoduo -v ON_ERROR_STOP=1 < database/migrations/008_mejoras_taller.sql`
y `docker compose up -d --build api`. Las rutas existentes siguen funcionando igual (todas las etapas quedan secuenciales) y las imágenes ya subidas se muestran al taller en su tamaño original hasta que se suba una versión nueva.

**Actualizar a 1.2.2:** respaldo, luego
`docker compose exec -T db psql -U kotoduo -d kotoduo -v ON_ERROR_STOP=1 < database/migrations/009_permisos_materiales.sql`
y `docker compose up -d --build api`. Los materiales existentes no cambian; solo cambia quién puede modificarlos.

## 4. Instalación sin Docker (opción B)

```bash
uv sync                                                         # dependencias en .venv
uv run python scripts/servidor_local.py                         # cuentas de ejemplo con contraseña "demo"
```

**Presentaciones:** `--acceso-rapido` (o `KOTODUO_ACCESO_RAPIDO=1`) muestra en el ingreso una tarjeta por cuenta activa que completa el usuario y la contraseña de demostración. Entrega esa contraseña a quien abra la página, por eso viene apagado y **nunca** se activa en una instalación con cuentas reales.

El script:

1. Inicia un PostgreSQL 16 embebido (`pgserver`) con datos en `~/.local/share/kotoduo/pgdata` (fuera del proyecto, porque pgserver no admite espacios en la ruta; se cambia con `KOTODUO_DATOS_LOCALES`).
2. Si la base no existe, aplica las migraciones como propietario y habilita `kotoduo_app`.
3. Conecta la API con `kotoduo_app` y, si no hay usuarios, carga la demostración.
4. Sirve la aplicación en <http://127.0.0.1:8000>.

Opciones: `--reiniciar` (borra la base local y la recrea, útil antes de una demostración), `--host 0.0.0.0` (acceso desde teléfonos), `--puerto 8080`.

## 5. Variables reconocidas por la API

| Variable | Defecto | Descripción |
|---|---|---|
| `DATABASE_URL` | — (obligatoria) | Conexión con la cuenta `kotoduo_app`. |
| `COOKIE_SECURE` | `true` | Marca la cookie `Secure` y agrega HSTS. Desactivar solo sin HTTPS. |
| `SESION_HORAS` | `10` | Vigencia de la sesión. |
| `LOGIN_MAX_FALLOS` | `5` | Intentos fallidos por usuario antes del bloqueo. |
| `LOGIN_MAX_FALLOS_IP` | `30` | Intentos fallidos por IP antes del bloqueo. |
| `LOGIN_VENTANA_MIN` | `15` | Ventana y duración del bloqueo, en minutos. |
| `WHATSAPP_PROVEEDOR` | `apagado` | Avisos por WhatsApp: `apagado`, `simulado` (se ven en `#/whatsapp-simulador`; `servidor_local.py` lo usa por defecto) o `meta` (Cloud API de Meta). |
| `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN` | — | Datos de la app de Meta. Con `meta` son obligatorios: sin ellos la API no arranca. Nunca en el repositorio. |
| `WHATSAPP_API_VERSION` | `v26.0` | Versión de la Graph API. |
| `KOTODUO_DESPACHADOR` | `1` | `0` apaga el envío en segundo plano (las pruebas lo llaman a mano). |

## 6. Migraciones

| Archivo | Contenido |
|---|---|
| `001_nucleo_productivo.sql` | Roles, usuarios, áreas, órdenes, líneas, etapas, historial, función de transición, vista de resumen. |
| `002_flujo_completo.sql` | Roles ventas/diseño, tipos de trabajo y plantillas, versiones de diseño y bloqueo de producción, sesiones, intentos de acceso, auditoría, triggers de solo inserción, protección de etapas iniciadas, límites de longitud, vista ampliada. |
| `003_permisos_aplicacion.sql` | Cuenta `kotoduo_app` con privilegios mínimos por tabla y columna. |
| `004_catalogo_base.sql` | Áreas productivas y rutas modelo de bordado, sublimación, letreros, grabado y confección. |
| `005_indice_rol_usuarios.sql` | Índice faltante detectado por la prueba CP-BD-06. |
| `006_registro_produccion.sql` | Unidades buenas y merma por etapa (función `registrar_produccion`, solo inserción). |
| `007_operacion_completa.sql` | Archivos de diseño (imagen/PDF con SHA-256), prioridad, entrega y anulación, notas, materiales que bloquean el inicio, categoría de la detención, productos congelados al iniciar. |
| `008_mejoras_taller.sql` | Copia reducida de las imágenes para el taller; rutas modelo editables (permisos de administración); etapas en paralelo y traspaso parcial (funciones `motivo_espera`, `unidades_recibidas`, `inicio_grupo`), con las reglas en `cambiar_estado_etapa` y `registrar_produccion`. |
| `009_permisos_materiales.sql` | Materiales solo mediante funciones (`agregar_material`, `marcar_material`, `quitar_material`): marcar disponible, solo coordinación y administración; ventas, solo antes de que empiece la producción; nadie cambia los de una etapa iniciada. |
| `010_capacidades.sql` | Permisos por perfil en las tablas `capacidades` y `capacidades_rol`, con `tiene_capacidad()` (ADR 0001). |
| `011_acciones_etapa.sql` | Qué se puede hacer con cada etapa lo decide la base: `impedimento_etapa`, `etapa_disponible`, `bloqueo_etapa` y `acciones_etapa`. |
| `012_notificaciones.sql` | Incidencias (una por detención, resueltas con comentario), teléfono y consentimiento de WhatsApp, bandeja de salida `notificaciones` con sus triggers y las funciones del botón «Marcar resuelta» (ADR 0002). |

Regla del equipo: una migración aplicada **no se edita**; los cambios van en una migración nueva.

## 7. Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| `permission denied ... docker.sock` | El usuario no está en el grupo `docker`. | `sudo usermod -aG docker $USER` y volver a iniciar sesión, o anteponer `sudo`. |
| `Definir POSTGRES_PASSWORD en .env` | Falta `.env` o la variable. | Paso 3.1. |
| `api` reinicia en bucle con `password authentication failed` | Se cambió `APP_DB_PASSWORD` después de crear el volumen. | `docker compose down -v` y volver a iniciar, o `ALTER ROLE kotoduo_app PASSWORD '...'`. |
| El login no mantiene la sesión | `COOKIE_SECURE=true` usando `http://`. | Usar HTTPS o `COOKIE_SECURE=false` en red local. |
| "Demasiados intentos fallidos" | 5 fallos de esa cuenta desde ese mismo equipo (15 min), 30 fallos desde una IP, o demora creciente tras 10 fallos desde equipos distintos. | Esperar el tiempo indicado, o como propietario: `DELETE FROM kotoduo.intentos_acceso WHERE NOT exitoso;` |
| El teléfono dice "La conexión no es privada" | No tiene instalado el certificado de la autoridad local. | Instalar `kotoduo-autoridad-local.crt` (paso 3.6). |
| `https://<IP>` falla con error de TLS | `SNI` no coincide con la IP con que se entra. | `scripts/https_local.sh <IP>` de nuevo con la IP correcta. |
| No aparece "Instalar app" ni las notificaciones | Se entra por `http://<IP>:8000`. | Entrar por `https://<IP>` (paso 3.6). |
| El teléfono no abre la app | Cortafuegos o red distinta. | Misma Wi-Fi, abrir el puerto 8000, usar la IP del equipo. |
| `servidor_local.py`: "La ruta de datos no puede tener espacios" | `KOTODUO_DATOS_LOCALES` apunta a una ruta con espacios. | Usar una ruta sin espacios. |
