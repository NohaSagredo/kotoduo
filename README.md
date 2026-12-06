# Kotoduo · Control de producción

[![Pruebas](https://github.com/NohaSagredo/kotoduo/actions/workflows/pruebas.yml/badge.svg)](https://github.com/NohaSagredo/kotoduo/actions/workflows/pruebas.yml) · versión 1.2.0 · [novedades](CHANGELOG.md)

Aplicación web adaptable a teléfonos para que cada trabajador de Kotoduo sepa **qué trabajo le toca, en qué etapa está cada orden y cuál es la actividad y el área siguiente**, sin depender de la presencia de la encargada de producción.

## Qué hace

| Perfil | Puede |
|---|---|
| **Ventas** | Registrar órdenes **paso a paso** (normales o urgentes, con borrador si se interrumpe) con productos, especificaciones y materiales necesarios (sin contactos ni montos); elegir el tipo de trabajo que carga la ruta; registrar versiones de diseño **con su imagen o PDF**; corregir productos mientras no comience la producción; registrar la **entrega**; **importar** los trabajos vigentes desde la planilla Excel (CSV) con revisión fila por fila. |
| **Diseño** | Revisar la bandeja de diseños **viendo la imagen** y aprobar o pedir corrección con observaciones. Sin aprobación, producción queda bloqueada. |
| **Coordinación** | Ver el tablero (en proceso, detenidas con su causa y hace cuánto, atrasadas, urgentes, listas para entregar), ajustar y **reordenar** rutas, asignar responsables, marcar **materiales** disponibles, operar cualquier etapa, **entregar o anular** órdenes; poner etapas **en paralelo** o con **traspaso parcial** de unidades; imprimir la **hoja de trabajo con código QR**; marcar **resueltas las incidencias** con un comentario, en la app o desde **WhatsApp**. Revisar los **indicadores** del taller y descargarlos para Excel. |
| **Operación** | Ver "Mi trabajo" con la **imagen del diseño** que debe producir: iniciar, detener con tipo de impedimento y motivo, reanudar y completar etapas; registrar unidades buenas y merma; **tomar** trabajo sin responsable de su área; al terminar ve la actividad y el área siguientes. Recibe **avisos** cuando una etapa suya queda disponible y ve en su tarjeta cómo se resolvió el problema que reportó. |
| **Administración** | Crear y desactivar cuentas, cambiar perfiles, gestionar áreas, definir los **tipos de trabajo y sus rutas modelo**, revisar la bitácora de auditoría, ver los indicadores y **exportar los datos personales** de una persona cuando los pida. |

Todos los perfiles consultan el estado de cualquier orden y su historial (quién, cuándo y por qué), dejan **notas** en la orden para avisarse entre áreas y reciben **avisos** de lo que les toca (en la campana, con HTTPS como notificación del teléfono y, si lo aceptan, **por WhatsApp**). La app se **instala** en el teléfono y abre aunque se corte la red, avisando que lo que se ve puede no estar al día.

**Indicadores del taller:** cumplimiento de entregas, días del ingreso a la entrega, merma por área, causas de detención y dónde se demora el trabajo (espera, trabajo y detención por área), calculados con lo que ya se registra al trabajar. Cada gráfico trae su tabla de datos.

**Privacidad (Ley 19.628 y Ley 21.719):** aviso de privacidad visible desde el ingreso, minimización de datos (de los clientes solo el nombre), plazos de conservación y exportación de los datos de una persona en un archivo JSON, que queda registrada en la bitácora.

Reglas del negocio que se cumplen en la base de datos (no solo en la pantalla): sin diseño aprobado no se produce; sin materiales no se inicia la etapa; los productos quedan fijos cuando empieza la producción; solo se entrega una orden con todas sus etapas completas; una orden entregada o anulada ya no cambia; el archivo de diseño aprobado no se puede reemplazar.

## Inicio rápido

### Opción A · Docker

```bash
cp .env.example .env              # completar POSTGRES_PASSWORD y APP_DB_PASSWORD
docker compose up -d --build
docker compose run --rm api python -m app.cli demo   # datos de demostración (opcional)
# historial sintético de semanas anteriores para los indicadores (opcional)
docker compose exec -T db psql -U kotoduo -d kotoduo -v ON_ERROR_STOP=1 < database/demo/historico.sql
```

Abrir <http://localhost:8000>. Desde un teléfono en la misma red: `http://<IP-del-equipo>:8000`.

Con **HTTPS en la red del taller** (necesario para instalar la app y recibir notificaciones en el teléfono):

```bash
scripts/https_local.sh 192.168.1.50      # IP fija del equipo; exporta kotoduo-autoridad-local.crt para instalar en los teléfonos
```

Cuando Kotoduo tenga dominio propio basta con `SITIO=taller.kotoduo.cl` y `TLS=correo@kotoduo.cl` en `.env` (certificado de Let's Encrypt). Ver [docs/IMPLEMENTACION.md](docs/IMPLEMENTACION.md).

### Opción B · Sin Docker (PostgreSQL embebido)

Requiere [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run python scripts/servidor_local.py --reiniciar
```

Para una presentación, `--acceso-rapido` agrega al ingreso una tarjeta por cuenta de demostración que entra con un toque. Está apagado por defecto y no debe usarse con cuentas reales.

Detalle paso a paso, variables y solución de problemas: [docs/IMPLEMENTACION.md](docs/IMPLEMENTACION.md).

### Cuentas de demostración

Todas usan la contraseña `demo` (o la definida en `KOTODUO_DEMO_PASSWORD`). Son solo para probar la app.

| Usuario | Persona (ficticia) | Perfil | Área |
|---|---|---|---|
| `admin` | Administración Kotoduo | Administración | — |
| `coordinacion` | Paula Rivas | Coordinación | — |
| `ventas` | Tomás Vera | Ventas | — |
| `diseno` | Camila Soto | Diseño | Diseño |
| `lmunoz` | Luis Muñoz | Operación | Bordado |
| `aperez` | Ana Pérez | Operación | Sublimación |
| `dlagos` | Diego Lagos | Operación | Impresión gran formato |
| `rjara` | Rosa Jara | Operación | Terminaciones |

En producción no se carga la demostración: `python -m app.cli crear-admin --identificador ... --nombre ...`.

## Pruebas

```bash
uv run pytest                                  # 163 casos: funcionales, borde, seguridad, BD, concurrencia, carga, indicadores, privacidad, WhatsApp…
uv run python scripts/generar_registro.py      # actualiza docs/REGISTRO_PRUEBAS.md
uv run --script scripts/prueba_e2e.py          # 36 pasos con navegador real (4 de accesibilidad WCAG 2.2 AA) (requiere el servidor local; NAVEGADOR=firefox|webkit)
uvx pip-audit -r requirements.txt              # vulnerabilidades conocidas en las dependencias
```

Cada cambio que llega a GitHub ejecuta las pruebas y construye la imagen Docker ([.github/workflows/pruebas.yml](.github/workflows/pruebas.yml)); Dependabot avisa cada semana de dependencias nuevas o con fallas de seguridad. Mantención, respaldos y evolución: [docs/PLAN_MANTENCION.md](docs/PLAN_MANTENCION.md).

## Tecnologías

| Capa | Tecnología | Motivo |
|---|---|---|
| Base de datos | PostgreSQL 16 | Integridad con CHECK/FK, funciones PL/pgSQL, JSONB para especificaciones variables, compatible con Amazon RDS. |
| API | Python 3.12 · FastAPI · psycopg 3 | Validación con Pydantic, documentación OpenAPI automática (`/api/docs`), SQL parametrizado. |
| Interfaz | HTML + CSS + JavaScript, sin compilación | Carga rápida en teléfonos y compatible con una CSP estricta. Las librerías van incluidas en `app/static/vendor/` (sin CDN). |
| Movimiento | [Motion](https://motion.dev) | Transiciones con física de resorte y la pestaña activa que se desliza. La K trazada y la ruta de proceso del ingreso son SVG y CSS propios, sin dependencias. Respeta "reducir movimiento". |
| Vista 3D | [model-viewer](https://modelviewer.dev) (Google) | El arte aprobado sobre el producto (polera, camiseta, letrero, placa), con realidad aumentada en teléfonos compatibles. Se descarga solo al abrir la vista 3D. |
| Seguridad | Argon2id, sesiones de servidor, CSRF, CSP | Ver [docs/SEGURIDAD.md](docs/SEGURIDAD.md). |
| Entorno | Docker Compose · uv | Mismo entorno de ejecución en cualquier equipo. |

## Estructura

```
app/                 API FastAPI y frontend
  main.py            aplicación, cabeceras de seguridad, manejo de errores
  security.py        contraseñas, sesiones, CSRF, bloqueo por intentos, roles
  modelos.py         validación de entrada (Pydantic)
  routers/           auth · ordenes (etapas, diseño, historial) · operacion · indicadores · admin (catálogos, cuentas, datos personales)
  cli.py             crear administrador / cargar demostración
  static/            index.html · app.js · styles.css
    vendor/          Motion y model-viewer (con sus licencias)
    modelos/         modelos 3D .glb (generados por scripts/modelos_3d.py)
  demo/              imágenes de diseño de los datos de ejemplo (lámina y arte aislado)
database/
  migrations/        001 núcleo · 002 flujo completo · 003 permisos · 004 catálogo · 005 índice · 006 producción · 007 operación
  init/              inicialización del contenedor PostgreSQL
  demo/              historico.sql: semanas anteriores sintéticas para probar los indicadores
tests/               pruebas automatizadas (pytest) con registro de evidencia
scripts/             servidor local, respaldo diario, prueba E2E, capturas, generador del registro, modelos 3D
docs/                implementación, modelo de datos, seguridad, plan y registro de pruebas,
                     resultados, equipo, capturas
evidencia/           resultados.json y e2e.json de la última ejecución; seguridad/ (OWASP ZAP, pip-audit)
.github/             integración continua y Dependabot
```

## Documentación

- [Manual de usuario](docs/MANUAL_USUARIO.md) (uso de la aplicación por perfil)
- [Manual de uso del sistema](docs/MANUAL_USO.md) (puesta en marcha, operación diaria, respaldos y problemas)
- [Implementación y configuración del entorno](docs/IMPLEMENTACION.md)
- [Modelo de datos](docs/MODELO_DATOS.md) · [Glosario](GLOSSARY.md) · Decisiones: [ADR 0001](docs/adr/0001-reglas-en-postgresql.md), [ADR 0002](docs/adr/0002-avisos-whatsapp.md)
- [Seguridad](docs/SEGURIDAD.md)
- [Plan de pruebas](docs/PLAN_PRUEBAS.md) · [Registro de ejecución](docs/REGISTRO_PRUEBAS.md)
- [Resultados, discrepancias y recomendaciones](docs/RESULTADOS_Y_RECOMENDACIONES.md)
- [Plan de mantención](docs/PLAN_MANTENCION.md) · [Piloto en el taller](docs/PILOTO.md) · [Novedades por versión](CHANGELOG.md)
- [Trabajo en equipo](docs/EQUIPO.md)

## Créditos

Identidad de [Kotoduo](https://kotoduo.cl): logo oficial (`app/static/marca/`, versiones para fondo oscuro y claro y el símbolo como ícono), tipografía Montserrat y la paleta de la marca: tinta `#111316`, azules del logo (`#18487D` → `#3D8FD5` → cian `#08E6FF`) y naranja `#FF5208` para la acción principal. La puntada (líneas discontinuas) une las etapas y separa secciones; el color de estado se usa solo para comunicar. Modo claro y oscuro según el sistema.

Tipografías, todas con SIL Open Font License 1.1 e incluidas en `app/static/fuentes/` para que la app funcione sin internet:

- [Montserrat](https://github.com/JulietaUla/Montserrat) para títulos (la tipografía de la marca).
- [Inter](https://rsms.me/inter/) para el texto.
- [Geist Mono](https://github.com/vercel/geist-font) para códigos de orden y cifras.

Librerías de interfaz: [Motion](https://motion.dev) (MIT) y [model-viewer](https://modelviewer.dev) (Apache 2.0), con sus licencias en `app/static/vendor/`. Los modelos 3D son propios, generados por código.
