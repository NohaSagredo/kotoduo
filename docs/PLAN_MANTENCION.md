# Plan de mantención · Kotoduo

Este plan asegura que el sistema siga funcionando, seguro y útil para el taller en el tiempo. Define **qué se hace, quién lo hace, cada cuánto, con qué herramienta y con qué recursos**, y cómo se mide si se está cumpliendo.

> Todo lo que puede automatizarse ya está automatizado en el repositorio: pruebas en cada cambio (GitHub Actions), aviso semanal de dependencias (Dependabot), respaldo diario con verificación de restauración (`scripts/respaldo.sh`) y versión visible (`/api/salud`). Las tareas manuales que quedan son revisiones y decisiones.

## 1. Qué se mantiene

| Componente | Detalle | Riesgo si no se mantiene |
|---|---|---|
| Aplicación (API + interfaz) | Python 3.12, FastAPI, Starlette, psycopg; HTML/CSS/JS con Motion y model-viewer | Fallas sin corregir, vulnerabilidades publicadas |
| Base de datos | PostgreSQL 16, migraciones `database/migrations/` | Pérdida de datos, lentitud con el volumen |
| Entorno | Imagen Docker (`python:3.12-slim`, `postgres:16`), servidor del taller | Imagen base con fallas de seguridad |
| Datos | Órdenes, historial, imágenes de diseño, cuentas | Pérdida irrecuperable sin respaldo probado |
| Documentación | Manuales, este plan, `CHANGELOG.md` | Dependencia de personas para operar |

## 2. Roles y responsabilidades

| Rol | Quién | Responsabilidades |
|---|---|---|
| **Responsable técnico** | Desarrollador a cargo del sistema (inicialmente, el equipo que lo construyó) | Corregir fallas, revisar y aprobar actualizaciones de Dependabot, publicar versiones, aplicar migraciones, revisar alertas de seguridad, restauración trimestral. |
| **Administración de Kotoduo** | Dueña del sistema | Crear y desactivar cuentas, atender solicitudes de datos personales, custodiar la copia externa de respaldos, aprobar cambios que afecten la operación. |
| **Usuaria clave** | Coordinación de producción | Reportar problemas y mejoras, validar cada versión nueva antes de usarla en el taller, revisar los indicadores. |
| **Usuarios** | Ventas, diseño y operación | Reportar errores con la pantalla, la acción y la hora. |

**Canal de reporte:** cada problema o mejora se registra como *issue* en GitHub (lo crea el responsable técnico si llega por otro medio), con severidad, pasos para reproducirlo y la versión instalada.

## 3. Tipos de mantenimiento

| Tipo | Qué incluye | Se activa por | Ejemplo en Kotoduo |
|---|---|---|---|
| **Correctivo** | Corregir fallas de funcionamiento | Reporte de un usuario, prueba fallida, error en registros | AUD-09: una acción quedaba sin terminar si dos animaciones se cruzaban; se corrigió con una prueba E2E que lo cubre. |
| **Preventivo** | Evitar fallas antes de que ocurran | Calendario (sección 4) | Respaldo diario y verificación semanal de la restauración; revisión de cuentas inactivas. |
| **Adaptativo** | Ajustar el sistema a cambios del entorno: leyes, dependencias, infraestructura | Nueva versión de una dependencia, cambio legal, cambio de servidor | AUD-07: actualización de FastAPI/Starlette por 7 vulnerabilidades publicadas; aviso de privacidad y exportación de datos por la Ley 21.719. |
| **Perfectivo** | Mejorar o agregar funciones según el uso | Solicitudes de coordinación, indicadores de uso | Vista de indicadores (v1.1.0); hoja con QR, rutas en paralelo, rutas modelo, importación, avisos, app instalable y HTTPS (v1.2.0); próximas mejoras en la sección 9. |

## 4. Calendario de tareas

| Frecuencia | Tarea | Responsable | Herramienta | Tiempo estimado |
|---|---|---|---|---|
| **Cada cambio** | Pruebas automatizadas (142), E2E en Chromium, Firefox y WebKit, y construcción de la imagen Docker; no se instala nada en rojo | Automático | GitHub Actions | 0 (≈ 3 min de máquina) |
| **Diaria (21:00)** | Respaldo de la base de datos, comprobado y con retención de 30 días | Automático | `scripts/respaldo.sh` + cron | 0 |
| **Diaria** | El sistema responde al abrir la jornada (`/api/salud`) | Coordinación | Navegador | 1 min |
| **Semanal (lunes)** | Restauración automática del último respaldo en una base temporal | Automático | `scripts/respaldo.sh verificar` | 0 |
| **Semanal** | Revisar el registro de respaldos y las solicitudes de Dependabot | Responsable técnico | GitHub, `respaldos/respaldo.log` | 20 min |
| **Semanal** | Copiar los respaldos fuera del servidor (disco externo o nube de la empresa) | Administración | Disco externo | 10 min |
| **Mensual** | Instalar las actualizaciones aprobadas (versión PARCHE) siguiendo la sección 6 | Responsable técnico | Docker Compose | 1 h |
| **Mensual** | Auditoría de dependencias | Responsable técnico | `uvx pip-audit -r requirements.txt` | 10 min |
| **Mensual** | Revisar la bitácora (accesos fallidos, anulaciones, exportaciones de datos) | Administración | Administración → Bitácora | 20 min |
| **Mensual** | Revisar los indicadores del taller con coordinación y recoger mejoras | Responsable técnico + coordinación | Vista Indicadores | 30 min |
| **Trimestral** | Restauración completa en otro equipo, cronometrada (objetivo ≤ 2 h) | Responsable técnico | `pg_restore`, Docker | 1,5 h |
| **Trimestral** | Escaneo de seguridad de la aplicación | Responsable técnico | OWASP ZAP (`zap-baseline.py`) | 30 min |
| **Trimestral** | Revisión de cuentas: desactivar las que ya no se usan, verificar perfiles | Administración | Administración | 15 min |
| **Trimestral** | Tamaño de la base y consultas lentas (sección 8) | Responsable técnico | `psql`, pruebas de carga | 30 min |
| **Semestral** | Actualizar la imagen base y PostgreSQL a la última versión menor de la 16 | Responsable técnico | Dependabot, Docker | 1 h |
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

**Contingencia ante una caída (S1):** coordinación imprime cada mañana el tablero desde el navegador (Ctrl+P), y si el sistema cae se anota a mano el avance; al volver el servicio se registran los cambios con su motivo ("registro posterior a contingencia"). Para volver a operar: reiniciar con `docker compose up -d`; si la base está dañada, restaurar el último respaldo (sección 7).

## 6. Actualizaciones y versiones

- Versiones semánticas (`CHANGELOG.md`): PARCHE para correcciones, MENOR para funciones compatibles, MAYOR si cambian datos o procedimientos.
- Dependabot propone las actualizaciones; solo se aceptan con la integración continua en verde.
- Cada cambio de base de datos es una **migración nueva y numerada**; una migración aplicada nunca se edita.

**Instalar una versión nueva en el taller** (fuera del horario de trabajo):
1. `scripts/respaldo.sh` (respaldo inmediato).
2. `git pull` (o copiar la carpeta de la nueva versión).
3. Si hay migraciones nuevas: aplicarlas en orden (`docs/IMPLEMENTACION.md`, sección 6).
4. `docker compose up -d --build api`.
5. Verificar `/api/salud` (debe mostrar la versión nueva) y que coordinación pueda abrir el tablero y una orden.
6. Avisar al taller qué cambió (resumen del `CHANGELOG.md`).

**Volver atrás** si algo falla: `git checkout <versión anterior>` y `docker compose up -d --build api`; si la migración ya modificó datos, restaurar el respaldo del paso 1.

**En AWS la instalación es automática** (`docs/DESPLIEGUE_AWS.md`): cuando coordinación valida una versión, el responsable técnico la **publica con una etiqueta** (`git tag -a v1.3.0` y `git push origin v1.3.0`). Esa noche, a las 22:00, el servidor la instala solo si la integración continua está en verde. Antes respalda en S3 y, si la versión nueva no responde, vuelve a la anterior. Los pasos 1 a 5 se hacen sin intervención; el aviso al taller (paso 6) sigue siendo manual.

## 7. Respaldos y recuperación

| Objetivo | Valor | Cómo se cumple |
|---|---|---|
| Pérdida máxima de datos (RPO) | 24 horas | Respaldo automático diario a las 21:00 |
| Tiempo máximo para volver a operar (RTO) | 2 horas | Restauración documentada y practicada cada trimestre |
| Retención | 30 días en el servidor + copia semanal externa | `KOTODUO_RETENCION_DIAS=30`; disco externo |
| Verificación | Semanal automática; completa y cronometrada cada trimestre | `scripts/respaldo.sh verificar` |

Configuración en el servidor (una vez):
```bash
crontab -e
0 21 * * * cd /opt/kotoduo && scripts/respaldo.sh >> respaldos/respaldo.log 2>&1
0 8 * * 1  cd /opt/kotoduo && scripts/respaldo.sh verificar >> respaldos/respaldo.log 2>&1
```
Los respaldos contienen datos personales y no van cifrados: la carpeta `respaldos/` queda con permisos solo para su dueño y el disco externo se guarda bajo llave.

## 8. Rendimiento, optimización y capacidad

- **Línea base medida** (`tests/test_06_concurrencia_carga.py`, en cada cambio): 20 usuarios simultáneos con p95 < 1 s; 100 órdenes en paralelo con p95 < 2 s; consultas del tablero con 5.000 órdenes < 1,5 s.
- **Crecimiento esperado:** las imágenes de diseño son lo que más ocupa (hasta 5 MB cada una). Con unas 40 órdenes al mes y 1 a 2 imágenes por orden, la base crece del orden de 0,5 a 1 GB al año.
- **Revisión trimestral:** tamaño (`SELECT pg_size_pretty(pg_database_size('kotoduo'))`), las tablas que más crecen y el tiempo de las pantallas principales.
- **Umbrales de acción:**
  - Si una pantalla tarda más de 1 s de forma habitual, revisar índices y consultas.
  - Si la base supera 10 GB, mover las imágenes de diseño a almacenamiento de archivos (S3 o disco) dejando en la base solo su huella SHA-256.
  - Si el disco del servidor pasa del 70 %, ampliarlo o limpiar respaldos antiguos.
- PostgreSQL ejecuta `autovacuum` por defecto; después de cargas masivas (por ejemplo, la importación del Excel) se ejecuta `ANALYZE`.

## 9. Escalabilidad y evolución

| Etapa | Cuándo | Qué cambia |
|---|---|---|
| **Actual** · servidor en el taller | Un taller, uso en la red local | Docker Compose en un PC; teléfonos por Wi-Fi |
| **Nube** · AWS (EC2 + RDS, según la arquitectura de diseño) | Se necesita entrar desde fuera del taller, se abre otra sede o una caída del PC deja de ser aceptable | Misma imagen y migraciones; HTTPS obligatorio (`COOKIE_SECURE=true`); respaldos administrados por RDS |
| **Crecimiento** | Más de 50 usuarios simultáneos o base > 10 GB | Imágenes en S3, varias instancias de la API detrás de un balanceador, réplica de lectura para indicadores |

**Hoja de ruta de mejoras** (mantenimiento perfectivo, a validar con coordinación):

| Prioridad | Mejora | Fundamento | Esfuerzo estimado |
|---|---|---|---|
| Alta | Piloto de 4 semanas (2 de línea base, 2 con operarios) según [PILOTO.md](PILOTO.md) | La autonomía del trabajador es el criterio de éxito; `scripts/comparar_piloto.py` lo mide | 4 semanas de acompañamiento |
| Alta | Dominio propio y certificado de Let's Encrypt | Los teléfonos dejan de instalar la autoridad local | 2 h (más el trámite del dominio) |
| Media | Avisos por correo o WhatsApp Business | Para quien no tiene la app abierta ni instalada | 16 h |
| Media | Imágenes de diseño en almacenamiento de objetos (S3) | Respaldos más livianos con volumen alto | 16 h |
| Baja | Código de orden sugerido y duplicar una orden | Ahorro de digitación | 6 h |

Hechas en 1.2.0: importación desde la planilla, avisos, rutas modelo desde Administración, indicadores en planilla, hoja de trabajo con QR, etapas en paralelo y traspaso parcial, E2E en Firefox y WebKit, HTTPS local.

## 10. Recursos

| Recurso | Detalle | Costo |
|---|---|---|
| Responsable técnico | ≈ 6 h al mes: tareas semanales 1,5 h, mensuales 2 h, trimestrales a anuales prorrateadas 1 h y 1,5 h de margen para revisar actualizaciones y correcciones menores. Las incidencias mayores y las mejoras se cotizan aparte | Según las horas y la tarifa acordadas con Kotoduo |
| Administración y coordinación | ≈ 2 h al mes (copias externas, bitácora, cuentas, indicadores) | Tiempo interno |
| Servidor | PC del taller existente con Docker | Sin costo adicional |
| Copia externa | Disco externo de 1 TB (compra única) o carpeta en la nube de la empresa | Compra única |
| Herramientas | GitHub (repositorio, Actions, Dependabot), Docker, pip-audit, OWASP ZAP, pytest, Playwright | Gratuitas (código abierto o plan gratuito) |
| Nube (solo si se pasa a la etapa "Nube") | EC2 + RDS + almacenamiento de respaldos | Cotizar en la calculadora de AWS con la carga real antes de decidir |

## 11. Indicadores del mantenimiento

| Indicador | Meta | Cómo se mide |
|---|---|---|
| Respaldos diarios exitosos | 100 % | `respaldos/respaldo.log` |
| Restauración trimestral dentro del objetivo | ≤ 2 h | Registro del simulacro |
| Incidencias S1 y S2 resueltas en plazo | ≥ 90 % | *Issues* de GitHub |
| Vulnerabilidades conocidas en dependencias | 0 con más de 7 días sin corregir | Dependabot, `pip-audit` |
| Rama principal en verde | 100 % del tiempo | GitHub Actions |
| Disponibilidad en horario del taller | ≥ 99 % | Reportes de caída y registro de contingencias |

## 12. Documentación que se mantiene al día

Con cada versión se actualizan `CHANGELOG.md`, el manual que corresponda (`docs/MANUAL_USUARIO.md` o `docs/MANUAL_USO.md`), el registro de pruebas (`docs/REGISTRO_PRUEBAS.md`, generado) y, si cambia la base de datos, `docs/MODELO_DATOS.md`. Así cualquier responsable técnico nuevo puede continuar sin depender de quien construyó el sistema.
