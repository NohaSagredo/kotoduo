# Trabajo en equipo

Equipo de desarrollo: Rodrigo Peña · Jorge Essus.

## Distribución del trabajo

| Módulo | Archivos principales | Responsable | Apoyo / revisión |
|---|---|---|---|
| Modelo de datos y migraciones | `database/migrations/` | Rodrigo Peña | Jorge Essus |
| Seguridad: autenticación, sesiones, permisos | `app/security.py`, `app/routers/auth.py`, migración 003 | Rodrigo Peña | Jorge Essus |
| API de órdenes, etapas, diseño y operación diaria | `app/routers/ordenes.py`, `app/routers/operacion.py`, `app/modelos.py` | Rodrigo Peña | Jorge Essus |
| Administración y catálogos | `app/routers/admin.py`, `app/cli.py` | Rodrigo Peña | Jorge Essus |
| Interfaz web y diseño visual | `app/static/` | Jorge Essus | Rodrigo Peña |
| Entorno (Docker, servidor local) | `Dockerfile`, `compose.yaml`, `scripts/servidor_local.py` | Jorge Essus | Rodrigo Peña |
| Plan, ejecución y registro de pruebas | `tests/`, `scripts/prueba_e2e.py`, `docs/PLAN_PRUEBAS.md` | Jorge Essus | Rodrigo Peña |
| Indicadores del taller e historial de demostración | `app/routers/indicadores.py`, `database/demo/historico.sql` | Rodrigo Peña | Jorge Essus |
| Protección de datos personales (exportación) | `app/routers/admin.py` | Rodrigo Peña | Jorge Essus |
| Integración continua, Dependabot y respaldos | `.github/`, `scripts/respaldo.sh` | Jorge Essus | Rodrigo Peña |
| Rutas en paralelo, rutas modelo, importación y avisos (1.2) | migración 008, `app/routers/importacion.py`, `app/routers/avisos.py`, `app/routers/admin.py` | Rodrigo Peña | Jorge Essus |
| Imágenes saneadas, QR y bloqueo por equipo (1.2) | `app/imagenes.py`, `app/routers/operacion.py`, `app/security.py` | Rodrigo Peña | Jorge Essus |
| App instalable, hoja de trabajo, avisos en pantalla y tuteo (1.2) | `app/static/` (`sw.js`, manifiesto, íconos) | Jorge Essus | Rodrigo Peña |
| HTTPS local con Caddy y E2E en tres navegadores (1.2) | `deploy/Caddyfile`, `scripts/https_local.sh`, `.github/workflows/` | Jorge Essus | Rodrigo Peña |
| Piloto en el taller | `docs/PILOTO.md`, `scripts/comparar_piloto.py` | Ambos | — |
| Plan de mantención | `docs/PLAN_MANTENCION.md`, `CHANGELOG.md` | Ambos | — |
| Documentación | `README.md`, `docs/` | Ambos | — |

Criterio de reparto: Rodrigo concentra lo que vive en el servidor (datos, reglas y seguridad) y Jorge lo que ve y valida el usuario (interfaz, entorno y pruebas). Cada uno revisa los módulos del otro (columna "Apoyo / revisión").

## Acuerdos de trabajo

| Tema | Acuerdo |
|---|---|
| Idioma | Código, comentarios, mensajes y documentación en español (requisito de la contraparte), excepto palabras reservadas del lenguaje. |
| Ramas | `main` siempre funcional; una rama por cambio (`feature/diseno`, `fix/login-ip`). |
| Integración | Antes de unir a `main`: `uv run pytest` sin fallos (GitHub Actions lo comprueba en cada cambio) y revisión del compañero. |
| Base de datos | Una migración aplicada no se edita; los cambios van en una migración nueva numerada. |
| Pruebas | Cada caso nuevo documenta en su docstring `ID · título`, `Datos:` y `Esperado:`, y anota lo obtenido en `evidencia["obtenido"]`. |
| Defectos | Se registran en `docs/RESULTADOS_Y_RECOMENDACIONES.md` con causa, corrección y prueba que lo verifica. |
| Secretos | Nunca en el repositorio: solo en `.env` (excluido por `.gitignore`). |

## Documentación del código para el equipo

- Cada módulo comienza con un docstring que explica su responsabilidad y los patrones de seguridad que aplica.
- La API se documenta sola en `/api/docs` (OpenAPI).
- Las reglas de negocio de la BD están comentadas en las migraciones y resumidas en [MODELO_DATOS.md](MODELO_DATOS.md).
