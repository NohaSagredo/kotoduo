# Plan de pruebas

## 1. Objetivo

Verificar que Kotoduo cumple las necesidades del negocio (cada trabajador conoce su trabajo, la etapa actual y la siguiente actividad y área), que protege los datos y el acceso según el perfil, y que se comporta correctamente con datos límite, uso simultáneo y volumen.

## 2. Alcance

**Incluye:** API, reglas de la base de datos, interfaz web (escritorio y móvil), seguridad de aplicación, concurrencia, carga y volumen.
**Incluye además:** compatibilidad con Chromium, Firefox y WebKit (motor de Safari) y el despliegue HTTPS local con Caddy.
**Excluye:** infraestructura AWS (no desplegada en esta etapa) y pruebas de usabilidad con trabajadores reales, que se hacen en el [piloto en el taller](PILOTO.md) con su propio protocolo y encuesta.

## 3. Casos de uso cubiertos

| ID | Caso de uso | Actor principal |
|---|---|---|
| CU-01 | Ingresar y cerrar sesión | Todos |
| CU-02 | Registrar orden con productos y especificaciones | Ventas |
| CU-03 | Registrar y revisar versiones de diseño | Diseño (ventas registra) |
| CU-04 | Planificar la ruta y asignar responsables | Coordinación |
| CU-05 | Ejecutar una etapa: iniciar, detener con motivo, reanudar, completar | Operación |
| CU-06 | Consultar "Mi trabajo" y la siguiente actividad | Operación |
| CU-07 | Consultar el tablero y el detalle de una orden | Todos |
| CU-08 | Consultar historial y auditoría | Coordinación, administración |
| CU-09 | Administrar cuentas, perfiles y áreas | Administración |
| CU-10 | Cambiar la propia contraseña | Todos |
| CU-11 | Registrar unidades buenas y merma de una etapa | Operación |
| CU-12 | Adjuntar y ver la imagen del diseño | Ventas/diseño adjuntan; todos ven |
| CU-13 | Tomar trabajo sin responsable de mi área | Operación |
| CU-14 | Notas de la orden | Todos |
| CU-15 | Prioridad, entrega y anulación de la orden | Ventas, coordinación |
| CU-16 | Corregir productos y reordenar la ruta antes de producir | Ventas, coordinación |
| CU-17 | Materiales e insumos que habilitan el inicio | Coordinación, ventas |
| CU-18 | Detener con tipo de impedimento | Operación, coordinación |
| CU-19 | Consultar los indicadores del taller | Coordinación, administración |
| CU-20 | Consultar el aviso de privacidad y exportar los datos de una persona | Todos (aviso) · administración (exportación) |
| CU-21 | Imprimir la hoja de trabajo y abrir la orden con su código QR | Coordinación (imprime) · todos (escanean) |
| CU-22 | Etapas en paralelo y traspaso parcial de unidades | Coordinación (configura) · operación |
| CU-23 | Administrar tipos de trabajo y sus rutas modelo | Administración |
| CU-24 | Importar órdenes desde la planilla | Ventas, coordinación |
| CU-25 | Recibir avisos (campana y notificaciones) | Todos |
| CU-26 | Descargar los indicadores para Excel y comparar el piloto | Coordinación, administración |
| CU-27 | Instalar la app y usarla con la red cortada; acceso por HTTPS | Todos |
| CU-28 | Resolver una incidencia con un comentario (en Kotoduo o desde WhatsApp) | Coordinación, administración |
| CU-29 | Recibir avisos por WhatsApp con consentimiento | Todos |

## 4. Estrategia y niveles

| Nivel / tipo | Técnica | Herramienta | Archivo |
|---|---|---|---|
| Integración API + BD (funcional) | Escenario de negocio completo, de extremo a extremo por API | pytest + TestClient | `tests/test_03_flujo.py` |
| Autenticación y sesiones | Casos positivos y negativos | pytest | `tests/test_01_autenticacion.py` |
| Autorización | Matriz perfil × operación | pytest parametrizado | `tests/test_02_autorizacion.py` |
| Borde / validación | Análisis de valores límite y clases de equivalencia | pytest parametrizado | `tests/test_04_datos.py` |
| Integridad y privilegios de la BD | Acceso directo con la cuenta de la app y con el propietario | psycopg | `tests/test_04_datos.py` |
| Seguridad (OWASP) | Inyección SQL, XSS, cabeceras, tamaño, fugas de información | pytest | `tests/test_05_seguridad.py` |
| Registro de producción | Reglas de cantidades y permisos | pytest | `tests/test_07_produccion.py` |
| Operación diaria (CU-12 a 18) | Reglas de negocio, permisos, archivos maliciosos y bloqueos en la BD | pytest + psycopg | `tests/test_08_negocio.py` |
| Indicadores y datos personales (CU-19, 20) | Cálculo, consistencia entre series, período, permisos, coherencia del historial y exportación | pytest + psycopg | `tests/test_09_gestion.py` |
| Versión 1.2 (CU-21 a 27) y acceso | Imágenes con EXIF y bombas de descompresión, QR, flujos en paralelo y traspaso, rutas modelo, importación con errores y codificación de Windows, avisos por perfil, CSV, bloqueo por equipo, demora progresiva, app instalable, piloto | pytest + Pillow + TestClient con IP de cliente | `tests/test_10_mejoras.py` |
| Incidencias y WhatsApp (CU-28, 29) | Bandeja de salida, firma del webhook, botón → comentario, reintentos, consentimiento y permisos | pytest + simulador firmado | `tests/test_13_whatsapp.py` |
| Concurrencia | 10 solicitudes simultáneas sincronizadas con barrera | uvicorn real + hilos | `tests/test_06_concurrencia_carga.py` |
| Estrés y volumen | 400 lecturas con 20 usuarios; 100 escrituras paralelas; 5.000 órdenes | uvicorn real + hilos | `tests/test_06_concurrencia_carga.py` |
| Interfaz (E2E) | Recorridos con clics en navegador real, móvil y escritorio | Playwright: Chromium, Firefox y WebKit | `scripts/prueba_e2e.py` (en GitHub, los tres navegadores en cada cambio) |
| HTTPS local | Certificado, HSTS, redirección, cookie `Secure`, IP real tras el proxy y cabecera falsificada | curl contra Caddy | `scripts/https_local.sh` |

## 5. Matriz de trazabilidad caso de uso ↔ casos de prueba

| Caso de uso | Casos de prueba |
|---|---|
| CU-01 Ingresar | CP-AUT-01, 02, 03, 04, 05, 06 · CP-AUZ-02 · CP-E2E-01 |
| CU-02 Registrar orden | CP-FUN-01, 14 · CP-BOR-01 (16 casos), 02 · CP-AUZ-01 · CP-SEG-02, 04, 08 · CP-CAR-02 · CP-E2E-06, 31 (paso a paso y borrador) |
| CU-03 Diseño | CP-FUN-03, 04, 05, 10 · CP-AUZ-05 · CP-BD-03 · CP-E2E-04, 05 |
| CU-04 Planificar ruta | CP-FUN-02, 12, 15, 16 · CP-BD-04 · CP-AUZ-01 |
| CU-05 Ejecutar etapa | CP-FUN-06, 07, 08, 10 · CP-AUZ-04 · CP-BD-01 · CP-CON-01 · CP-E2E-02, 03 |
| CU-11 Registrar producción (buenas y merma) | CP-PRO-01 a 05 (8 ejecuciones) · CP-E2E-10 |
| CU-06 Mi trabajo | CP-FUN-09 · CP-CAR-01 · CP-E2E-02, 04 |
| CU-07 Tablero y detalle | CP-FUN-11, 17 · CP-SEG-01 · CP-CAR-01, 03 · CP-E2E-07, 09 |
| CU-08 Historial y auditoría | CP-FUN-10, 13 · CP-BD-02 · CP-SEG-09 · CP-E2E-07 |
| CU-09 Administración | CP-AUT-03, 06, 08 · CP-AUZ-06 · CP-BOR-03 · CP-FUN-15 · CP-SEG-06 · CP-E2E-08 |
| CU-10 Cambiar contraseña | CP-AUT-07 |
| CU-12 Imagen del diseño | CP-NEG-01, 02 (5 casos), 03, 16 · CP-E2E-13, 14 (vista 3D) |
| CU-13 Tomar trabajo | CP-NEG-04, 05 · CP-E2E-11 |
| CU-14 Notas | CP-NEG-06 |
| CU-15 Prioridad, entrega y anulación | CP-NEG-07, 08, 09, 10 · CP-FUN-17 · CP-E2E-09, 12 |
| CU-16 Productos y ruta | CP-NEG-11, 12 |
| CU-17 Materiales | CP-NEG-13, 14 · CP-E2E-05 |
| CU-18 Tipo de detención | CP-NEG-15 · CP-E2E-03 |
| CU-19 Indicadores | CP-IND-01, 02, 03, 04 (5 perfiles), 05 · CP-E2E-15 |
| CU-20 Privacidad y datos personales | CP-PRI-01, 02 (3 perfiles) · CP-SEG-03 · CP-E2E-16 |
| CU-21 Hoja de trabajo y QR | CP-MEJ-03 · CP-E2E-17, 18 |
| CU-22 Paralelo y traspaso parcial | CP-MEJ-04, 05, 06 · CP-E2E-22 |
| CU-23 Rutas modelo | CP-MEJ-07, 15 · CP-E2E-21 |
| CU-24 Importar planilla | CP-MEJ-08, 09, 15 · CP-E2E-20 |
| CU-25 Avisos | CP-MEJ-10, 15 · CP-E2E-19 |
| CU-26 Indicadores para Excel y piloto | CP-MEJ-11, 15, 16 · CP-E2E-23 |
| CU-27 App instalable, sin conexión y HTTPS | CP-MEJ-14 · CP-E2E-24 · verificación HTTPS ([SEGURIDAD](SEGURIDAD.md)) |
| CU-28 Resolver incidencias | CP-WSP-01, 04, 05, 06, 09 · CP-E2E-32 |
| CU-29 Avisos por WhatsApp | CP-WSP-01, 02, 03, 07, 08 · CP-AUZ-07 · CP-E2E-32 |
| Imágenes y acceso (seguridad) | CP-MEJ-01, 02, 12, 13 |

Los 29 casos de uso tienen pruebas positivas y negativas. El detalle de cada caso (datos, resultado esperado y obtenido) está en el [registro de ejecución](REGISTRO_PRUEBAS.md); el docstring de cada función de prueba es su especificación.

## 6. Entorno y datos de prueba

- **Automatizadas:** cada ejecución crea un PostgreSQL 16 temporal, aplica las **migraciones reales** como propietario y conecta la API con la cuenta de **mínimo privilegio** `kotoduo_app`, igual que en producción. Al terminar, el servidor y sus datos se eliminan.
- **Datos:** la carga de demostración (`app/cli.py demo`): 8 cuentas de los 5 perfiles y 6 órdenes que cubren todos los estados (en proceso, detenida, esperando diseño, diseño rechazado, completada, sin planificar), más el historial sintético `database/demo/historico.sql` (46 órdenes cerradas en 13 semanas, semilla fija) para los indicadores. Las pruebas crean sus propios registros con prefijos (`FLUJO-`, `BORDE-`, `CARGA-`, `VOL-`) para no interferir entre sí.
- **E2E:** servidor local reiniciado (`scripts/servidor_local.py --reiniciar`) antes de **cada** navegador (los pasos crean y cambian datos) y navegador sin interfaz en tamaños de teléfono (390×844) y escritorio (1366×900). `NAVEGADOR=firefox` o `webkit` elige el motor.

## 7. Protocolo de ejecución

1. Instalar dependencias: `uv sync`.
2. Ejecutar la suite: `uv run pytest`. Cada prueba registra lo obtenido en `evidencia/resultados.json`.
3. Generar el registro: `uv run python scripts/generar_registro.py` → `docs/REGISTRO_PRUEBAS.md`.
4. Interfaz: iniciar `uv run python scripts/servidor_local.py --reiniciar` y ejecutar `uv run --script scripts/prueba_e2e.py` → `evidencia/e2e.json` (se incorpora al registro en el paso 3).
5. Ante un fallo: registrar la discrepancia en [RESULTADOS_Y_RECOMENDACIONES.md](RESULTADOS_Y_RECOMENDACIONES.md) con causa, corrección y prueba que la verifica; corregir; repetir desde el paso 2. **No se modifica una prueba para que pase si el defecto está en el sistema.**

## 8. Criterios de aceptación

| Criterio | Umbral |
|---|---|
| Casos funcionales, de seguridad y de BD | 100 % aprobados |
| Matriz de permisos | Ningún perfil ejecuta una operación fuera de su atribución |
| Concurrencia | Una sola transición aceptada ante solicitudes simultáneas; historial sin duplicados |
| Estrés de lectura (20 usuarios) | 100 % de respuestas correctas; p95 < 1 s |
| Estrés de escritura (100 órdenes paralelas) | 100 % creadas; p95 < 2 s |
| Volumen (5.000 órdenes) | Consultas del tablero y del detalle < 1,5 s |
| Interfaz | Todos los pasos E2E aprobados y 0 errores de JavaScript |
| Indicadores | Las series de cada gráfico suman lo mismo que las cifras del resumen |
| Dependencias | 0 vulnerabilidades conocidas (`pip-audit`) |

## 9. Resultado de la última ejecución

137/137 ejecuciones automatizadas y 24/24 pasos E2E aprobados en Chromium y en Firefox, con 0 errores de JavaScript. En GitHub, en cada cambio se ejecutan las pruebas automatizadas y la E2E en Chromium, Firefox y WebKit (`.github/workflows/pruebas.yml`). Ver [REGISTRO_PRUEBAS.md](REGISTRO_PRUEBAS.md) y el análisis en [RESULTADOS_Y_RECOMENDACIONES.md](RESULTADOS_Y_RECOMENDACIONES.md).
