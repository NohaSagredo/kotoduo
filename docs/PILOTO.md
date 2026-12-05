# Piloto en el taller

Cómo poner Kotoduo a prueba con trabajadores reales durante cuatro semanas y decidir, con cifras,
si se adopta. El criterio de éxito es la **autonomía**: que cada persona sepa qué hacer y qué sigue
sin preguntarle a la encargada, sin que empeoren los plazos ni la merma.

> Las cifras de la base de demostración son **sintéticas**: sirven para ver cómo se calculan los
> indicadores, no para concluir nada del taller. Las conclusiones salen solo de este piloto.

## Calendario

| Semana | Qué pasa | Quién |
|---|---|---|
| 0 | Sistema en AWS (`docs/DESPLIEGUE_AWS.md`) con acceso rápido apagado, cuentas y tipos de trabajo cargados; importación de las órdenes vigentes desde la planilla | Responsable técnico y administración |
| 1–2 | **Línea base**: se trabaja como siempre (sin Kotoduo) y se anota a mano lo que dice la tabla de abajo | Encargada de producción |
| 3–4 | **Piloto**: 2 o 3 operarios (idealmente de áreas distintas) y la coordinación trabajan con Kotoduo; las demás áreas siguen igual | Operarios del piloto y coordinación |
| 5 | Comparación (`scripts/comparar_piloto.py`), encuesta y decisión | Dueños, coordinación |

Primer día del piloto: 20 minutos de inducción por persona con su propio teléfono: instalar la app
(«Agregar a pantalla de inicio»), activar los avisos, completar una etapa de prueba y escanear el QR
de una hoja de trabajo.

## Qué se mide

| Indicador | Antes (línea base) | Durante el piloto | Mejor si |
|---|---|---|---|
| Consultas a la encargada por día («¿qué hago?», «¿en qué va?», «¿dónde está el diseño?») | Planilla de conteo, una raya por consulta | Misma planilla | Baja |
| Entregas a tiempo | Cuaderno de entregas: fecha comprometida vs. fecha real | Kotoduo (Indicadores) | Sube |
| Días promedio de una orden | Cuaderno: fecha de ingreso vs. entrega | Kotoduo | Baja |
| Espera promedio entre etapas | Estimación de la encargada (horas) | Kotoduo (por área) | Baja |
| Merma | Conteo de unidades malas al cierre del día | Kotoduo (producción registrada) | Baja |
| Detenciones | Las que la encargada recuerde | Kotoduo (con causa) | No se juzga: al principio suben porque se registran |

La línea base se guarda en `piloto/linea_base.csv` y el conteo diario del piloto en
`piloto/consultas.csv` (separador `;`, se pueden editar en Excel):

```text
indicador;valor
cumplimiento;78
dias_promedio;6,5
espera_h;9
tasa_merma;3,1
consultas_dia;14
```

```text
fecha;cantidad
2027-01-04;11
2027-01-05;8
```

## Comparación

Al cerrar el piloto, en la EC2 (la base no es accesible desde fuera; se entra con
`aws ssm start-session`), con los CSV de la línea base copiados en `/opt/kotoduo/piloto/`:

```bash
cd /opt/kotoduo
docker compose --project-directory . -f deploy/aws/compose.yaml run --rm -T \
  -v "$PWD/scripts:/srv/scripts:ro" -v "$PWD/piloto:/srv/piloto" \
  api python scripts/comparar_piloto.py \
  --periodo "Semana 1:2027-01-04:2027-01-10" \
  --periodo "Semana 2:2027-01-11:2027-01-17" \
  --linea-base piloto/linea_base.csv --consultas piloto/consultas.csv > piloto/resultado.md
```

En una instalación local basta con `DATABASE_URL="postgresql://kotoduo_app:<clave>@localhost:5432/kotoduo" uv run python scripts/comparar_piloto.py …`.

El resultado es una tabla con la línea base, cada semana y el cambio de la última semana contra la
línea base (✅ mejora / ⚠️ empeora). Las cifras del sistema se calculan igual que en la vista
Indicadores, así que se pueden revisar ahí mismo.

## Encuesta de cierre (5 minutos, anónima)

Escala de 1 (muy en desacuerdo) a 5 (muy de acuerdo):

1. Sé qué trabajo me toca sin tener que preguntar.
2. Registrar el avance desde el teléfono me toma poco tiempo.
3. Cuando un trabajo se detiene, se entiende por qué y quién lo resuelve.
4. Ver el diseño en el teléfono (o en la hoja con QR) me evita errores.
5. Los avisos me llegan a tiempo y no me molestan.
6. Prefiero seguir usando Kotoduo a volver a la forma anterior.

Preguntas abiertas: ¿Qué fue lo más útil? ¿Qué te hizo perder tiempo? ¿Qué cambiarías primero?

Para coordinación, además: ¿cuántas veces al día revisaste el tablero? ¿Te enteraste antes de los
atrasos?

## Decisión

| Resultado | Decisión |
|---|---|
| Consultas bajan ≥ 30 %, entregas a tiempo y merma no empeoran, encuesta ≥ 4 en las preguntas 1 y 6 | Adoptar en todas las áreas |
| Consultas bajan, pero algún indicador empeora o la encuesta queda entre 3 y 4 | Corregir lo que señale la encuesta y repetir dos semanas |
| Consultas no bajan o la encuesta queda bajo 3 | Revisar con los operarios qué falta antes de seguir |

Los hallazgos se registran como solicitudes de cambio según `docs/PLAN_MANTENCION.md`.

## Cuidado de los datos

- Cada participante usa su propia cuenta; nadie comparte contraseña.
- La planilla de consultas no lleva nombres: solo la fecha y la cantidad.
- La encuesta es anónima y se destruye después de tabularla.
- Quien no quiera participar sigue trabajando como siempre, sin consecuencias.
