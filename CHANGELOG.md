# Novedades por versión

El proyecto usa versiones semánticas `MAYOR.MENOR.PARCHE`:
**MAYOR** cuando un cambio obliga a modificar datos o procedimientos existentes, **MENOR** cuando se agregan funciones compatibles y **PARCHE** para correcciones. La versión instalada se ve en `/api/salud` y en *Mi cuenta*.

## 1.1.0 · 2026-12-03

### Nuevo
- **Indicadores del taller** (coordinación y administración): entregas a tiempo, días del ingreso a la entrega, merma, detenciones, y cuatro gráficos (dónde se demora el trabajo por área, entregas por semana, merma por área y causas de detención), cada uno con su tabla de datos y detalle al pasar el mouse o con el teclado. Período de 30 días, 90 días o 12 meses.
- **Aviso de privacidad** público (Ley 19.628 y Ley 21.719, vigente desde el 1 de diciembre de 2026), enlazado desde el ingreso y desde *Mi cuenta*.
- **Exportación de datos personales**: administración descarga en JSON todo lo que el sistema guarda de una persona (derecho de acceso y portabilidad). Queda en la bitácora.
- **Historial de demostración** (`database/demo/historico.sql`): 46 órdenes cerradas en las últimas 13 semanas, sintéticas y reproducibles, para probar los indicadores.
- **Mantención automatizada**: integración continua en GitHub (pruebas + construcción de la imagen Docker), Dependabot semanal, script de respaldo diario con verificación de restauración (`scripts/respaldo.sh`) y [plan de mantención](docs/PLAN_MANTENCION.md).
- Versión visible en `/api/salud` y en *Mi cuenta*.
- Identidad oficial de Kotoduo (logo, Montserrat y paleta de kotoduo.cl).

### Seguridad
- FastAPI 0.115.12 → 0.165.1 (Starlette 0.46.2 → 1.10.0): corrige 7 vulnerabilidades publicadas de Starlette detectadas con `pip-audit` (AUD-07).
- Cabeceras `Cross-Origin-Embedder-Policy` y `Cross-Origin-Resource-Policy`, recomendadas por el escaneo de OWASP ZAP (AUD-08).

### Corregido
- Una acción podía quedar sin terminar si la animación de la tarjeta se cruzaba con la animación de entrada (por ejemplo, al tomar un trabajo apenas abierta la pantalla): ahora toda animación tiene un plazo máximo (AUD-09).

### Pruebas
- 118 ejecuciones automatizadas (13 nuevas: indicadores, coherencia del historial y datos personales) y 16 pasos E2E (2 nuevos).

## 1.0.0 · 2026-11-27

Primera versión completa: órdenes con productos y tabla de tallas, rutas por tipo de trabajo, diseño versionado con imagen y aprobación obligatoria, materiales que habilitan el inicio, registro de producción y merma, detenciones clasificadas, notas entre áreas, toma de trabajo libre, entrega y anulación, tablero con indicadores y vista por área, vista 3D del diseño, administración de cuentas y bitácora. Seguridad por capas (Argon2id, sesiones de servidor, CSRF, CSP, mínimo privilegio en la base de datos) y 105 pruebas automatizadas más 14 recorridos E2E.
