-- Kotoduo · Historial de demostración (opcional, solo para probar los indicadores).
--
-- Genera unas 46 órdenes YA CERRADAS durante las últimas 13 semanas, con su ruta, cambios de
-- estado, detenciones, producción y merma, para que la vista "Indicadores" tenga datos con
-- sentido. Son datos SINTÉTICOS y reproducibles (semilla fija): no representan mediciones reales
-- de Kotoduo.
--
-- Requiere los datos de demostración (python -m app.cli demo) y se ejecuta con el usuario
-- PROPIETARIO del esquema, porque escribe fechas pasadas que la aplicación nunca puede escribir:
--   docker compose exec -T db psql -U kotoduo -d kotoduo -v ON_ERROR_STOP=1 < database/demo/historico.sql
-- El servidor local (scripts/servidor_local.py) lo aplica solo al crear la base.
BEGIN;
SET LOCAL search_path = kotoduo, pg_temp;

DO $$
DECLARE
    -- Duración media de trabajo por área (horas) y tasa de merma esperada.
    trabajo_h CONSTANT jsonb := '{"BOR": 12, "SUB": 9, "IMP": 6, "CON": 16, "GRA": 7, "TER": 4, "INS": 5, "DES": 1.5}';
    merma_tasa CONSTANT jsonb := '{"BOR": 0.035, "SUB": 0.05, "IMP": 0.02, "CON": 0.025, "GRA": 0.015, "TER": 0.01}';
    -- Responsable habitual por área (como en la demostración).
    responsable CONSTANT jsonb := '{"BOR": "lmunoz", "SUB": "aperez", "IMP": "dlagos", "TER": "rjara",
                                    "CON": "aperez", "GRA": "dlagos", "INS": "dlagos", "DES": "rjara"}';
    tipos CONSTANT text[] := ARRAY['BORDADO', 'BORDADO', 'BORDADO', 'SUBLIMACION', 'SUBLIMACION', 'LETRERO',
                                   'LETRERO', 'GRABADO', 'CONFECCION', 'CONFECCION'];
    clientes CONSTANT text[] := ARRAY['Colegio Alemán', 'Club Deportivo Pucón', 'Clínica Alemana Temuco',
        'Municipalidad de Padre Las Casas', 'Liceo Pablo Neruda', 'Constructora Araucanía', 'Café del Sur',
        'Fundación Mapu', 'Escuela Los Avellanos', 'Club de Rugby Temuco', 'Ferretería El Roble',
        'Jardín Infantil Rayito', 'Turismo Lago Villarrica', 'Universidad Regional (demo)'];
    causas CONSTANT text[] := ARRAY['insumos', 'insumos', 'insumos', 'maquina', 'maquina', 'diseno', 'personal', 'calidad'];
    motivos CONSTANT jsonb := '{"insumos": "Falta de hilo o tinta; se pidió reposición",
                                "maquina": "Falla de la máquina; se llamó a mantención",
                                "diseno": "Duda en la medida del diseño; se consultó a diseño",
                                "personal": "Operario asignado con licencia médica",
                                "calidad": "Lote con fallas; se repite la revisión"}';
    v_ventas bigint; v_diseno bigint; v_coord bigint;
    n integer := 46;
    i integer;
    v_tipo text; v_tipo_id bigint; v_req boolean;
    v_orden bigint; v_cant integer;
    t timestamptz;          -- reloj de la orden
    v_creada timestamptz;
    v_plazo integer;
    r record;
    v_etapa bigint; v_actor bigint;
    v_inicio timestamptz;
    v_dur double precision;
    v_causa text;
    v_merma integer;
BEGIN
    SELECT id INTO v_ventas FROM usuarios WHERE identificador = 'ventas';
    SELECT id INTO v_diseno FROM usuarios WHERE identificador = 'diseno';
    SELECT id INTO v_coord FROM usuarios WHERE identificador = 'coordinacion';
    IF v_ventas IS NULL OR v_diseno IS NULL OR v_coord IS NULL THEN
        RAISE EXCEPTION 'Primero cargue los datos de demostración (python -m app.cli demo)';
    END IF;
    IF EXISTS (SELECT 1 FROM ordenes_trabajo WHERE codigo = 'OT-2026-0001') THEN
        RAISE NOTICE 'El historial de demostración ya estaba cargado';
        RETURN;
    END IF;

    PERFORM setseed(0.42);
    FOR i IN 1..n LOOP
        v_tipo := tipos[1 + floor(random() * array_length(tipos, 1))::int];
        SELECT id, requiere_diseno INTO v_tipo_id, v_req FROM tipos_trabajo WHERE codigo = v_tipo;
        -- Ingresos repartidos entre hace 95 y hace 18 días, en horario de oficina.
        v_creada := date_trunc('day', now() - make_interval(days => 95 - (i - 1) * 77 / (n - 1)))
                    + make_interval(hours => 9 + floor(random() * 8)::int, mins => floor(random() * 60)::int);
        v_plazo := 4 + floor(random() * 5)::int;
        v_cant := (ARRAY[12, 20, 25, 30, 40, 60, 80, 120])[1 + floor(random() * 8)::int];
        IF v_tipo = 'LETRERO' THEN v_cant := 1 + floor(random() * 3)::int; END IF;
        IF v_tipo = 'GRABADO' THEN v_cant := 8 + floor(random() * 20)::int; END IF;

        INSERT INTO ordenes_trabajo (codigo, cliente, descripcion, fecha_compromiso, creada_por, creada_en,
                                     tipo_trabajo_id, requiere_diseno, prioridad)
        VALUES (format('OT-2026-%s', lpad(i::text, 4, '0')), clientes[1 + floor(random() * array_length(clientes, 1))::int],
                (SELECT nombre FROM tipos_trabajo WHERE id = v_tipo_id) || ' · pedido de temporada',
                (v_creada AT TIME ZONE 'America/Santiago')::date + v_plazo, v_ventas, v_creada,
                v_tipo_id, v_req, CASE WHEN random() < 0.15 THEN 'urgente' ELSE 'normal' END)
        RETURNING id INTO v_orden;
        INSERT INTO lineas_orden (orden_id, producto, cantidad, especificaciones)
        VALUES (v_orden, 'Producto según ficha', v_cant, '{"origen": "historial de demostración"}');
        INSERT INTO auditoria (actor_id, accion, entidad, entidad_id, detalle, ocurrido_en)
        VALUES (v_ventas, 'crear', 'orden', v_orden, jsonb_build_object('origen', 'demo-historico'), v_creada);

        t := v_creada;
        -- Diseño: a veces una primera versión rechazada y luego la aprobada.
        IF v_req THEN
            IF random() < 0.25 THEN
                INSERT INTO disenos (orden_id, version, descripcion, estado, observaciones, registrado_por, registrado_en, revisado_por, revisado_en)
                VALUES (v_orden, 1, 'Primera propuesta', 'rechazado', 'Ajustar tamaño y colores según ficha',
                        v_diseno, t + interval '1 hour', v_diseno, t + interval '5 hours');
                t := t + interval '1 day';
                INSERT INTO disenos (orden_id, version, descripcion, estado, registrado_por, registrado_en, revisado_por, revisado_en)
                VALUES (v_orden, 2, 'Versión corregida', 'aprobado', v_diseno, t, v_diseno, t + interval '3 hours');
            ELSE
                INSERT INTO disenos (orden_id, version, descripcion, estado, registrado_por, registrado_en, revisado_por, revisado_en)
                VALUES (v_orden, 1, 'Propuesta aprobada', 'aprobado', v_diseno, t + interval '1 hour', v_diseno, t + interval '6 hours');
            END IF;
            t := t + interval '6 hours';
        END IF;

        FOR r IN SELECT p.posicion, p.actividad, p.area_id, a.codigo AS area
                 FROM plantilla_etapas p JOIN areas a ON a.id = p.area_id
                 WHERE p.tipo_trabajo_id = v_tipo_id ORDER BY p.posicion LOOP
            SELECT id INTO v_actor FROM usuarios WHERE identificador = responsable ->> r.area;
            INSERT INTO etapas_orden (orden_id, posicion, actividad, area_id, responsable_id, estado)
            VALUES (v_orden, r.posicion, r.actividad, r.area_id, v_actor, 'completada')
            RETURNING id INTO v_etapa;

            -- Espera hasta que alguien inicia la etapa (Confección y Terminaciones acumulan más cola).
            t := t + make_interval(secs => 3600 * (1 + random() * CASE WHEN r.area IN ('CON', 'TER') THEN 30 ELSE 14 END));
            v_inicio := t;
            INSERT INTO historial_etapas (etapa_id, actor_id, estado_anterior, estado_nuevo, ocurrido_en)
            VALUES (v_etapa, v_actor, 'pendiente', 'en_proceso', t);
            v_dur := (trabajo_h ->> r.area)::double precision * (0.6 + random() * 0.8)
                     * CASE WHEN v_cant >= 60 THEN 1.4 ELSE 1 END;

            -- Algunas etapas se detienen una vez (con su causa) y luego se reanudan.
            IF random() < 0.2 AND r.area NOT IN ('DES') THEN
                v_causa := causas[1 + floor(random() * array_length(causas, 1))::int];
                t := t + make_interval(secs => 3600 * v_dur * 0.4);
                INSERT INTO historial_etapas (etapa_id, actor_id, estado_anterior, estado_nuevo, motivo, categoria, ocurrido_en)
                VALUES (v_etapa, v_actor, 'en_proceso', 'pausada', motivos ->> v_causa, v_causa, t);
                t := t + make_interval(secs => 3600 * (2 + random() * CASE WHEN v_causa = 'insumos' THEN 30 ELSE 12 END));
                INSERT INTO historial_etapas (etapa_id, actor_id, estado_anterior, estado_nuevo, ocurrido_en)
                VALUES (v_etapa, v_actor, 'pausada', 'en_proceso', t);
                t := t + make_interval(secs => 3600 * v_dur * 0.6);
            ELSE
                t := t + make_interval(secs => 3600 * v_dur);
            END IF;

            IF merma_tasa ? r.area THEN
                v_merma := round(v_cant * (merma_tasa ->> r.area)::double precision * (random() * 2));
                INSERT INTO registros_produccion (etapa_id, actor_id, buenas, merma, nota, ocurrido_en)
                VALUES (v_etapa, v_actor, v_cant, v_merma,
                        CASE WHEN v_merma > 0 THEN 'Unidades falladas en el proceso; se repusieron' END,
                        v_inicio + (t - v_inicio) / 2);
            END IF;
            INSERT INTO historial_etapas (etapa_id, actor_id, estado_anterior, estado_nuevo, ocurrido_en)
            VALUES (v_etapa, v_actor, 'en_proceso', 'completada', t);
        END LOOP;

        -- Cierre: dos pedidos anulados por el cliente; el resto, entregados.
        IF i IN (9, 31) THEN
            UPDATE ordenes_trabajo SET cierre = 'anulada', cerrada_por = v_coord, motivo_cierre = 'El cliente canceló el pedido',
                   cerrada_en = least(t + interval '2 hours', now() - interval '1 day')
            WHERE id = v_orden;
        ELSE
            UPDATE ordenes_trabajo SET cierre = 'entregada', cerrada_por = v_coord,
                   cerrada_en = least(t + make_interval(secs => 3600 * (1 + random() * 20)), now() - interval '1 day')
            WHERE id = v_orden;
        END IF;
    END LOOP;
END
$$;

COMMIT;
