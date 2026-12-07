# Plan de mantención · Kotoduo

Este plan asegura que el sistema siga funcionando, seguro y útil para el taller en el tiempo. Define **qué se hace, quién lo hace, cada cuánto, con qué herramienta y con qué recursos**, y cómo se mide si se está cumpliendo.

> Todo lo que puede automatizarse ya está automatizado en el repositorio: pruebas en cada cambio (GitHub Actions), aviso semanal de dependencias (Dependabot), instalación de versiones nuevas solo con CI en verde y vuelta atrás automática, respaldo diario a S3 con prueba semanal de restauración, alarmas de CloudWatch y versión visible (`/api/salud`). El sistema está alojado en AWS (`docs/DESPLIEGUE_AWS.md`). Las tareas manuales que quedan son revisiones y decisiones.

## 1. Qué se mantiene

| Componente | Detalle | Riesgo si no se mantiene |
|---|---|---|
| Aplicación (API + interfaz) | Python 3.12, FastAPI, Starlette, psycopg; HTML/CSS/JS con Motion y model-viewer | Fallas sin corregir, vulnerabilidades publicadas |
| Base de datos | PostgreSQL 16, migraciones `database/migrations/` | Pérdida de datos, lentitud con el volumen |
| Infraestructura | AWS us-east-1: EC2 con Docker y Caddy (HTTPS con Let's Encrypt), RDS PostgreSQL 16, S3 para respaldos, SSM y CloudWatch; definida en `deploy/aws/kotoduo.yaml` | Imagen base o sistema con fallas de seguridad, certificados vencidos, costos sin control |
| Datos | Órdenes, historial, imágenes de diseño, cuentas | Pérdida irrecuperable sin respaldo probado |
| Documentación | Manuales, este plan, `CHANGELOG.md` | Dependencia de personas para operar |

## 2. Roles y responsabilidades

| Rol | Quién | Responsabilidades |
|---|---|---|
| **Responsable técnico** | Desarrollador a cargo del sistema (inicialmente, el equipo que lo construyó) | Corregir fallas, revisar y aprobar actualizaciones de Dependabot, publicar versiones, revisar alertas de seguridad y de CloudWatch, administrar la cuenta de AWS, restauración trimestral. |
| **Administración de Kotoduo** | Dueña del sistema | Crear y desactivar cuentas, atender solicitudes de datos personales, custodiar la copia mensual de respaldos fuera de AWS, aprobar cambios que afecten la operación y el gasto mensual en AWS. |
| **Usuaria clave** | Coordinación de producción | Reportar problemas y mejoras, validar cada versión nueva antes de usarla en el taller, revisar los indicadores. |
| **Usuarios** | Ventas, diseño y operación | Reportar errores con la pantalla, la acción y la hora. |

**Canal de reporte:** cada problema o mejora se registra como *issue* en GitHub (lo crea el responsable técnico si llega por otro medio), con severidad, pasos para reproducirlo y la versión instalada.

## 3. Tipos de mantenimiento

| Tipo | Qué incluye | Se activa por | Ejemplo en Kotoduo |
|---|---|---|---|
| **Correctivo** | Corregir fallas de funcionamiento | Reporte de un usuario, prueba fallida, error en registros | AUD-09: una acción quedaba sin terminar si dos animaciones se cruzaban; se corrigió con una prueba E2E que lo cubre. |
| **Preventivo** | Evitar fallas antes de que ocurran | Calendario (sección 4) | Respaldo diario y verificación semanal de la restauración; revisión de cuentas inactivas. |
| **Adaptativo** | Ajustar el sistema a cambios del entorno: leyes, dependencias, infraestructura | Nueva versión de una dependencia, cambio legal, cambio de servidor | AUD-07: actualización de FastAPI/Starlette por 7 vulnerabilidades publicadas; aviso de privacidad y exportación de datos por la Ley 21.719. |
| **Perfectivo** | Mejorar o agregar funciones según el uso | Solicitudes de coordinación, indicadores de uso | Vista de indicadores (v1.1.0); hoja con QR, rutas en paralelo, rutas modelo, importación, avisos, app instalable y HTTPS (v1.2.0); accesibilidad WCAG 2.2 AA (v1.3.0); incidencias y avisos por WhatsApp, y nueva orden paso a paso (v1.8.0); próximas mejoras en la sección 9. |

## 4. Calendario de tareas

| Frecuencia | Tarea | Responsable | Herramienta | Tiempo estimado |
|---|---|---|---|---|
| **Cada cambio** | Pruebas automatizadas (143), E2E en Chromium, Firefox y WebKit, y construcción de la imagen Docker; no se instala nada en rojo | Automático | GitHub Actions | 0 (≈ 3 min de máquina) |
| **Cada versión publicada** | Instalación nocturna (22:00) con respaldo previo, solo con CI en verde y con vuelta atrás si no responde | Automático | `remoto.sh auto` + cron en la EC2 | 0 |
| **Diaria (21:00)** | Respaldo de la base de datos, comprobado y subido a S3 (retención de 30 días); RDS guarda además 7 días de recuperación a cualquier punto | Automático | `remoto.sh respaldo` + cron; RDS | 0 |
| **Diaria** | Parches de seguridad del sistema operativo de la EC2 | Automático | `dnf-automatic` | 0 |
| **Continua** | Alarmas: EC2 que falla sus controles (AWS la recupera sola), CPU sobre 80 %, menos de 2 GB libres en la base | Automático | CloudWatch | 0 |
| **Diaria** | El sistema responde al abrir la jornada (`/api/salud`) | Coordinación | Navegador | 1 min |
| **Semanal (lunes)** | Restauración automática del último respaldo de S3 en una base temporal | Automático | `remoto.sh verificar` | 0 |
| **Semanal** | Revisar `desplegar.sh estado` (versión, respaldos, actualizaciones) y las solicitudes de Dependabot | Responsable técnico | GitHub, `desplegar.sh estado` | 20 min |
| **Mensual** | Publicar las actualizaciones aprobadas (versión PARCHE) siguiendo la sección 6 | Responsable técnico | GitHub (etiqueta de versión) | 1 h |
| **Mensual** | Revisar el gasto de AWS y que no haya recursos encendidos sin uso | Responsable técnico + administración | AWS Billing | 15 min |
| **Mensual** | Guardar una copia del último respaldo fuera de AWS | Administración | Disco externo bajo llave | 10 min |
| **Mensual** | Auditoría de dependencias | Responsable técnico | `uvx pip-audit -r requirements.txt` | 10 min |
| **Mensual** | Revisar la bitácora (accesos fallidos, anulaciones, exportaciones de datos) | Administración | Administración → Bitácora | 20 min |
| **Mensual** | Revisar los indicadores del taller con coordinación y recoger mejoras | Responsable técnico + coordinación | Vista Indicadores | 30 min |
| **Trimestral** | Restauración completa cronometrada en una base nueva (objetivo ≤ 2 h) | Responsable técnico | Respaldo de S3, `pg_restore` | 1,5 h |
| **Trimestral** | Escaneo de seguridad de la aplicación | Responsable técnico | OWASP ZAP (`zap-baseline.py`) | 30 min |
| **Trimestral** | Revisión de cuentas: desactivar las que ya no se usan, verificar perfiles | Administración | Administración | 15 min |
| **Trimestral** | Tamaño de la base y consultas lentas (sección 8) | Responsable técnico | `psql`, pruebas de carga | 30 min |
| **Semestral** | Actualizar la imagen base, el sistema de la EC2 y RDS a la última versión menor de PostgreSQL 16 | Responsable técnico | Dependabot, Docker, consola de RDS | 1 h |
| **Semestral** | Simulacro de contingencia: operar 30 minutos con la hoja impresa y luego registrar lo pendiente | Coordinación | Plan de contingencia (sección 5) | 30 min |
| **Anual** | Revisar el aviso de privacidad frente a la normativa vigente | Administración + responsable técnico | Ley 19.628 / 21.719, guías de la Agencia | 1 h |
| **Anual** | Planificar el cambio de versión mayor de PostgreSQL y de Python antes de su fin de soporte (PostgreSQL 16: noviembre de 2028; Python 3.12: octubre de 2028) | Responsable técnico | Calendarios de soporte oficiales | 2 h |

## 5. Gestión de incidencias

| Severidad | Definición | Primera respuesta | Solución o alternativa |
|---|---|---|---|
| **S1 · Crítica** | Nadie puede trabajar o hay riesgo de pérdida o exposición de datos | 2 horas hábiles | 1 día hábil (activar contingencia mientras tanto) |
| **S2 · Alta** | Un perfil completo no puede hacer una tarea principal | 4 horas hábiles | 2 días hábiles |
| **S3 · Media** | Falla con forma alternativa de trabajar | 1 día hábil | Próxima versión PARCHE (≤ 2 semanas) |
| **S4 · Baja** | Detalle visual o mejora | 3 días hábiles | Se prioriza en la hoja de ruta |

**Procedimiento correctivo** (el mismo que se usó en el desarrollo):
1. Registrar el *issue* con severidad, versión, perfil y pasos.
2. Reproducirlo y escribir primero la **prueba que falla**.
3. Corregir hasta que esa prueba y todas las demás pasen (la integración continua lo comprueba).
4. Publicar una versión PARCHE, anotar el cambio en `CHANGELOG.md` e instalar siguiendo la sección 6.
5. Cerrar el *issue* con la causa y la corrección (igual que las discrepancias de `docs/RESULTADOS_Y_RECOMENDACIONES.md`).

**Contingencia ante una caída (S1):** coordinación imprime cada mañana el tablero desde el navegador (Ctrl+P), y si el sistema cae se anota a mano el avance; al volver el servicio se registran los cambios con su motivo ("registro posterior a contingencia"). Para volver a operar: `deploy/aws/desplegar.sh estado` muestra qué falla; `iniciar` enciende EC2 y RDS si estaban detenidas; si la base está dañada, restaurar el último respaldo (sección 7).

## 6. Actualizaciones y versiones

- Versiones semánticas (`CHANGELOG.md`): PARCHE para correcciones, MENOR para funciones compatibles, MAYOR si cambian datos o procedimientos.
- Dependabot propone las actualizaciones; solo se aceptan con la integración continua en verde.
- Cada cambio de base de datos es una **migración nueva y numerada**; una migración aplicada nunca se edita.

**Publicar una versión** (la instalación en AWS es automática, `docs/DESPLIEGUE_AWS.md`):
1. Coordinación valida la versión candidata con los datos de demostración.
2. El responsable técnico anota el cambio en `CHANGELOG.md` y la publica con una etiqueta: `git tag -a v1.8.0` y `git push origin v1.8.0`.
3. Esa noche, a las 22:00 (fuera del horario del taller), el servidor la instala **solo si la integración continua está en verde**: antes sube un respaldo a S3 y aplica únicamente las migraciones pendientes.
4. Si la versión nueva no responde, vuelve sola a la anterior y lo deja en `/var/log/kotoduo-actualizacion.log`.
5. Al día siguiente, `/api/salud` muestra la versión nueva y coordinación abre el tablero y una orden.
6. Avisar al taller qué cambió (resumen del `CHANGELOG.md`).

Para una corrección urgente (S1) no se espera a la noche: `deploy/aws/desplegar.sh actualizar-ahora`.

**Volver atrás a mano** si algo falla después: `deploy/aws/desplegar.sh instalar <versión anterior>`; si la migración ya modificó datos, restaurar el respaldo que se subió en el paso 3.

## 7. Respaldos y recuperación

| Objetivo | Valor | Cómo se cumple |
|---|---|---|
| Pérdida máxima de datos (RPO) | 24 horas | Respaldo automático diario a las 21:00 |
| Tiempo máximo para volver a operar (RTO) | 2 horas | Restauración documentada y practicada cada trimestre |
| Retención | 30 días en S3 + 7 días de recuperación a cualquier punto en RDS + copia mensual fuera de AWS | Regla de ciclo de vida del bucket; `BackupRetentionPeriod: 7`; disco externo bajo llave |
| Verificación | Semanal automática; completa y cronometrada cada trimestre | `remoto.sh verificar` (restaura en una base temporal y cuenta órdenes) |

Las tareas programadas las deja `desplegar.sh instalar` en `/etc/cron.d/kotoduo`, con la hora de Chile; no hay que configurarlas a mano. Los respaldos contienen datos personales: el bucket está cifrado (AES-256), con acceso público bloqueado, y la base y los discos de la EC2 también están cifrados.

**Instalación local** (sin nube, por ejemplo para una sede sin Internet estable): `scripts/respaldo.sh` y `scripts/respaldo.sh verificar` cumplen el mismo papel con cron, guardando en `respaldos/` con permisos solo para su dueño y con una copia semanal en disco externo.

## 8. Rendimiento, optimización y capacidad

- **Línea base medida** (`tests/test_06_concurrencia_carga.py`, en cada cambio): 20 usuarios simultáneos con p95 < 1 s; 100 órdenes en paralelo con p95 < 2 s; consultas del tablero con 5.000 órdenes < 1,5 s.
- **Crecimiento esperado:** las imágenes de diseño son lo que más ocupa (hasta 5 MB cada una). Con unas 40 órdenes al mes y 1 a 2 imágenes por orden, la base crece del orden de 0,5 a 1 GB al año.
- **Revisión trimestral:** tamaño (`SELECT pg_size_pretty(pg_database_size('kotoduo'))`), las tablas que más crecen y el tiempo de las pantallas principales.
- **Umbrales de acción:**
  - Si una pantalla tarda más de 1 s de forma habitual, revisar índices y consultas.
  - Si la base supera 10 GB, mover las imágenes de diseño a almacenamiento de archivos (S3 o disco) dejando en la base solo su huella SHA-256.
  - Si quedan menos de 2 GB libres en RDS (alarma de CloudWatch), ampliar el almacenamiento; si la CPU de la EC2 se mantiene sobre 80 %, subir de `t3.small` a `t3.medium`.
- PostgreSQL ejecuta `autovacuum` por defecto; después de cargas masivas (por ejemplo, la importación del Excel) se ejecuta `ANALYZE`.

## 9. Escalabilidad y evolución

| Etapa | Cuándo | Qué cambia |
|---|---|---|
| **Actual** · AWS en una zona | Un taller; acceso desde el taller y desde fuera con HTTPS | EC2 `t3.small` + RDS `db.t3.micro` en una zona de disponibilidad; respaldo diario a S3; alarmas |
| **Producción del taller** | Fin del piloto con decisión de adopción | Cuenta de AWS propia de Kotoduo (el laboratorio académico apaga los recursos al cerrar la sesión), dominio propio e instancias reservadas para bajar el costo |
| **Crecimiento** | Más de 50 usuarios simultáneos, base > 10 GB u otra sede | RDS Multi-AZ, imágenes de diseño en S3, varias instancias de la API detrás de un balanceador, réplica de lectura para indicadores |

**Hoja de ruta de mejoras** (mantenimiento perfectivo, a validar con coordinación):

| Prioridad | Mejora | Fundamento | Esfuerzo estimado |
|---|---|---|---|
| Alta | Piloto de 4 semanas (2 de línea base, 2 con operarios) según [PILOTO.md](PILOTO.md) | La autonomía del trabajador es el criterio de éxito; `scripts/comparar_piloto.py` lo mide | 4 semanas de acompañamiento |
| Alta | Cuenta de AWS propia de Kotoduo y dominio propio en lugar de DuckDNS | Servicio continuo, sin depender de la sesión del laboratorio académico | 4 h (más el trámite del dominio) |
| Media | Avisos por correo o WhatsApp Business | Para quien no tiene la app abierta ni instalada | 16 h |
| Media | Imágenes de diseño en almacenamiento de objetos (S3) | Respaldos más livianos con volumen alto | 16 h |
| Baja | Código de orden sugerido y duplicar una orden | Ahorro de digitación | 6 h |

Hechas en 1.2.0: importación desde la planilla, avisos, rutas modelo desde Administración, indicadores en planilla, hoja de trabajo con QR, etapas en paralelo y traspaso parcial, E2E en Firefox y WebKit, HTTPS local. Hechas en 1.2.x a 1.4.1: despliegue en AWS con actualización automática, accesibilidad WCAG 2.2 AA, ingreso rediseñado y auditoría visual en teléfono, portátil y escritorio.

## 10. Recursos

| Recurso | Detalle | Costo |
|---|---|---|
| Responsable técnico | ≈ 6 h al mes: tareas semanales 1,5 h, mensuales 2 h, trimestrales a anuales prorrateadas 1 h y 1,5 h de margen para revisar actualizaciones y correcciones menores. Las incidencias mayores y las mejoras se cotizan aparte | Según las horas y la tarifa acordadas con Kotoduo |
| Administración y coordinación | ≈ 2 h al mes (bitácora, cuentas, indicadores, gasto de AWS) | Tiempo interno |
| Infraestructura | EC2 `t3.small`, RDS `db.t3.micro`, 40 GB, IP fija y S3 en AWS | Del orden de USD 0,05 por hora encendido; cotizar instancias reservadas para el horario real del taller |
| Respaldos | S3 (30 días) y copias automáticas de RDS (7 días) | Incluido en el costo anterior |
| Copia fuera de AWS | Disco externo de 1 TB para la copia mensual | Compra única |
| Herramientas | GitHub (repositorio, Actions, Dependabot), Docker, pip-audit, OWASP ZAP, pytest, Playwright | Gratuitas (código abierto o plan gratuito) |

## 11. Indicadores del mantenimiento

| Indicador | Meta | Cómo se mide |
|---|---|---|
| Respaldos diarios exitosos | 100 % | `/var/log/kotoduo-respaldo.log` (`desplegar.sh estado`) |
| Restauración trimestral dentro del objetivo | ≤ 2 h | Registro del simulacro |
| Incidencias S1 y S2 resueltas en plazo | ≥ 90 % | *Issues* de GitHub |
| Vulnerabilidades conocidas en dependencias | 0 con más de 7 días sin corregir | Dependabot, `pip-audit` |
| Rama principal en verde | 100 % del tiempo | GitHub Actions |
| Disponibilidad en horario del taller | ≥ 99 % | Alarmas de CloudWatch, reportes de caída y registro de contingencias |

## 12. Documentación que se mantiene al día

Con cada versión se actualizan `CHANGELOG.md`, el manual que corresponda (`docs/MANUAL_USUARIO.md` o `docs/MANUAL_USO.md`), el registro de pruebas (`docs/REGISTRO_PRUEBAS.md`, generado) y, si cambia la base de datos, `docs/MODELO_DATOS.md`. Así cualquier responsable técnico nuevo puede continuar sin depender de quien construyó el sistema.
