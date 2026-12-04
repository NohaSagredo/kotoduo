-- Kotoduo · Migración 008 (versión 1.2.0)
-- 1. Archivos de diseño: copia reducida para el taller (las imágenes ya llegan sin metadatos).
-- 2. Rutas modelo (tipos de trabajo) editables desde Administración.
-- 3. Etapas en paralelo y traspaso parcial de unidades entre etapas.
--
-- En una instalación existente se aplica una sola vez, con el propietario del esquema:
--   docker compose exec -T db psql -U kotoduo -d kotoduo -v ON_ERROR_STOP=1 < database/migrations/008_mejoras_taller.sql
BEGIN;

SET LOCAL search_path = kotoduo, pg_temp;

------------------------------------------------------------------------------
-- 1. Copia reducida del diseño
--    El original (alta resolución) lo ven diseño, ventas, coordinación y administración;
--    el taller ve una copia de hasta 1600 px, suficiente para producir (Ley 17.336).
------------------------------------------------------------------------------
ALTER TABLE archivos_diseno
    ADD COLUMN vista bytea CHECK (vista IS NULL OR octet_length(vista) BETWEEN 1 AND 5242880);

DROP FUNCTION adjuntar_archivo_diseno(bigint, bigint, text, text, bytea);
CREATE FUNCTION adjuntar_archivo_diseno(
    p_diseno_id bigint,
    p_actor_id bigint,
    p_nombre text,
    p_tipo_mime text,
    p_contenido bytea,
    p_vista bytea DEFAULT NULL
) RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_rol text;
    v_d disenos%ROWTYPE;
    v_id bigint;
BEGIN
    SELECT r.codigo INTO v_rol FROM usuarios u JOIN roles r ON r.id = u.rol_id
    WHERE u.id = p_actor_id AND u.activo;
    IF NOT FOUND OR v_rol NOT IN ('administracion', 'coordinacion', 'ventas', 'diseno') THEN
        RAISE EXCEPTION 'Sin permiso para adjuntar archivos de diseño' USING ERRCODE = '42501';
    END IF;
    SELECT * INTO v_d FROM disenos WHERE id = p_diseno_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Diseño inexistente' USING ERRCODE = 'P0002';
    END IF;
    PERFORM 1 FROM ordenes_trabajo WHERE id = v_d.orden_id FOR UPDATE;
    -- Lo que se revisa es lo que se produce: una versión revisada ya no recibe archivos.
    IF v_d.estado <> 'pendiente' THEN
        RAISE EXCEPTION 'Solo se adjuntan archivos a una versión por revisar' USING ERRCODE = '23514';
    END IF;
    IF (SELECT count(*) FROM archivos_diseno WHERE diseno_id = p_diseno_id) >= 4 THEN
        RAISE EXCEPTION 'Una versión admite hasta 4 archivos' USING ERRCODE = '23514';
    END IF;
    INSERT INTO archivos_diseno (diseno_id, nombre, tipo_mime, tamano, sha256, contenido, subido_por, vista)
    VALUES (p_diseno_id, btrim(p_nombre), p_tipo_mime, octet_length(p_contenido), sha256(p_contenido),
            p_contenido, p_actor_id, p_vista)
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;
REVOKE ALL ON FUNCTION adjuntar_archivo_diseno(bigint, bigint, text, text, bytea, bytea) FROM PUBLIC;

------------------------------------------------------------------------------
-- 3. Forma de avance de cada etapa
--    en_paralelo:      empieza junto con la etapa anterior (mismo grupo).
--    traspaso_parcial: empieza en cuanto la etapa anterior entrega unidades buenas,
--                      sin esperar que termine; nunca produce más de lo recibido.
--    Un "grupo" son etapas consecutivas unidas por en_paralelo; la ruta avanza de grupo en grupo.
------------------------------------------------------------------------------
ALTER TABLE etapas_orden
    ADD COLUMN en_paralelo boolean NOT NULL DEFAULT false,
    ADD COLUMN traspaso_parcial boolean NOT NULL DEFAULT false,
    ADD CONSTRAINT etapas_forma_avance CHECK (NOT (en_paralelo AND traspaso_parcial));
ALTER TABLE plantilla_etapas
    ADD COLUMN en_paralelo boolean NOT NULL DEFAULT false,
    ADD COLUMN traspaso_parcial boolean NOT NULL DEFAULT false,
    ADD CONSTRAINT plantilla_forma_avance CHECK (NOT (en_paralelo AND traspaso_parcial));

-- Posición de la etapa que encabeza el grupo de p_posicion (NULL si no hay etapas antes).
CREATE FUNCTION inicio_grupo(p_orden_id bigint, p_posicion integer) RETURNS integer
LANGUAGE sql STABLE
SET search_path = kotoduo, pg_temp
AS $$
    SELECT coalesce(
        (SELECT max(posicion) FROM etapas_orden
         WHERE orden_id = p_orden_id AND posicion <= p_posicion AND NOT en_paralelo),
        (SELECT min(posicion) FROM etapas_orden WHERE orden_id = p_orden_id AND posicion <= p_posicion));
$$;

-- Unidades buenas que ya entregó el grupo anterior a una etapa con traspaso parcial
-- (la menor entre sus etapas). NULL si la etapa no usa traspaso parcial o no tiene grupo anterior.
CREATE FUNCTION unidades_recibidas(p_etapa_id bigint) RETURNS integer
LANGUAGE sql STABLE
SET search_path = kotoduo, pg_temp
AS $$
    WITH e AS (SELECT orden_id, inicio_grupo(orden_id, posicion) AS ini FROM etapas_orden WHERE id = p_etapa_id),
    g AS (
        SELECT e.orden_id, e.ini, inicio_grupo(e.orden_id, e.ini - 1) AS ini_prev,
               (SELECT x.traspaso_parcial FROM etapas_orden x WHERE x.orden_id = e.orden_id AND x.posicion = e.ini) AS traspaso
        FROM e)
    SELECT min((SELECT coalesce(sum(p.buenas), 0)::int FROM registros_produccion p WHERE p.etapa_id = x.id))
    FROM g JOIN etapas_orden x ON x.orden_id = g.orden_id AND x.posicion >= g.ini_prev AND x.posicion < g.ini
    WHERE g.traspaso AND g.ini_prev IS NOT NULL;
$$;

-- Por qué una etapa pendiente todavía no puede iniciar según la ruta (NULL = puede iniciar).
-- Diseño y materiales se revisan aparte, en cambiar_estado_etapa().
CREATE FUNCTION motivo_espera(p_etapa_id bigint) RETURNS text
LANGUAGE plpgsql STABLE
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_orden bigint;
    v_ini integer;
    v_ini_prev integer;
    v_traspaso boolean;
BEGIN
    SELECT orden_id, inicio_grupo(orden_id, posicion) INTO v_orden, v_ini FROM etapas_orden WHERE id = p_etapa_id;
    IF NOT FOUND THEN
        RETURN 'Etapa inexistente';
    END IF;
    SELECT traspaso_parcial INTO v_traspaso FROM etapas_orden WHERE orden_id = v_orden AND posicion = v_ini;
    v_ini_prev := CASE WHEN v_traspaso THEN inicio_grupo(v_orden, v_ini - 1) END;
    IF v_ini_prev IS NULL THEN
        IF EXISTS (SELECT 1 FROM etapas_orden
                   WHERE orden_id = v_orden AND posicion < v_ini AND estado <> 'completada') THEN
            RETURN 'Existen etapas anteriores sin completar';
        END IF;
        RETURN NULL;
    END IF;
    -- Traspaso parcial: lo anterior al grupo previo debe estar completo, y cada etapa del grupo
    -- previo, completa o ya con unidades buenas registradas.
    IF EXISTS (SELECT 1 FROM etapas_orden
               WHERE orden_id = v_orden AND posicion < v_ini_prev AND estado <> 'completada') THEN
        RETURN 'Existen etapas anteriores sin completar';
    END IF;
    IF EXISTS (SELECT 1 FROM etapas_orden x
               WHERE x.orden_id = v_orden AND x.posicion >= v_ini_prev AND x.posicion < v_ini
                 AND x.estado <> 'completada'
                 AND NOT EXISTS (SELECT 1 FROM registros_produccion p WHERE p.etapa_id = x.id AND p.buenas > 0)) THEN
        RETURN 'La etapa anterior aún no entrega unidades';
    END IF;
    RETURN NULL;
END;
$$;

CREATE OR REPLACE FUNCTION cambiar_estado_etapa(
    p_etapa_id bigint,
    p_estado_nuevo text,
    p_actor_id bigint,
    p_motivo text DEFAULT NULL,
    p_categoria text DEFAULT NULL
) RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_orden_id bigint;
    v_etapa etapas_orden%ROWTYPE;
    v_rol text;
    v_evento_id bigint;
    v_diseno text;
    v_cierre text;
    v_faltan text[];
    v_espera text;
BEGIN
    SELECT orden_id INTO v_orden_id FROM etapas_orden WHERE id = p_etapa_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Etapa inexistente' USING ERRCODE = 'P0002';
    END IF;

    -- El mismo orden de bloqueo serializa las transiciones de una orden.
    SELECT cierre INTO v_cierre FROM ordenes_trabajo WHERE id = v_orden_id FOR UPDATE;
    SELECT * INTO v_etapa FROM etapas_orden WHERE id = p_etapa_id FOR UPDATE;

    SELECT r.codigo INTO v_rol
    FROM usuarios u JOIN roles r ON r.id = u.rol_id
    WHERE u.id = p_actor_id AND u.activo;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Usuario inexistente o inactivo' USING ERRCODE = '42501';
    END IF;
    IF v_rol NOT IN ('operacion', 'coordinacion', 'administracion') THEN
        RAISE EXCEPTION 'El rol % no actualiza etapas', v_rol USING ERRCODE = '42501';
    END IF;
    IF v_rol = 'operacion' AND v_etapa.responsable_id IS DISTINCT FROM p_actor_id THEN
        RAISE EXCEPTION 'Etapa no asignada al usuario' USING ERRCODE = '42501';
    END IF;
    IF v_cierre IS NOT NULL THEN
        RAISE EXCEPTION 'La orden está % y ya no se modifica', v_cierre USING ERRCODE = '23514';
    END IF;

    IF p_estado_nuevo IS NULL OR NOT (
        (v_etapa.estado = 'pendiente' AND p_estado_nuevo = 'en_proceso') OR
        (v_etapa.estado = 'en_proceso' AND p_estado_nuevo IN ('pausada', 'completada')) OR
        (v_etapa.estado = 'pausada' AND p_estado_nuevo = 'en_proceso')
    ) THEN
        RAISE EXCEPTION 'Transición no permitida: % -> %', v_etapa.estado, p_estado_nuevo
            USING ERRCODE = '23514';
    END IF;

    IF p_estado_nuevo = 'pausada' AND nullif(btrim(p_motivo), '') IS NULL THEN
        RAISE EXCEPTION 'La pausa requiere un motivo' USING ERRCODE = '23514';
    END IF;
    IF p_categoria IS NOT NULL AND p_estado_nuevo <> 'pausada' THEN
        RAISE EXCEPTION 'La categoría solo aplica a una detención' USING ERRCODE = '23514';
    END IF;

    -- Orden de la ruta: secuencial, salvo etapas en paralelo o con traspaso parcial (migración 008).
    IF p_estado_nuevo = 'en_proceso' AND v_etapa.estado = 'pendiente' THEN
        v_espera := motivo_espera(p_etapa_id);
        IF v_espera IS NOT NULL THEN
            RAISE EXCEPTION '%', v_espera USING ERRCODE = '23514';
        END IF;
    END IF;
    -- Con traspaso parcial una etapa empieza antes, pero no termina antes que las anteriores.
    IF p_estado_nuevo = 'completada' AND EXISTS (
        SELECT 1 FROM etapas_orden
        WHERE orden_id = v_orden_id AND estado <> 'completada'
          AND posicion < inicio_grupo(v_orden_id, v_etapa.posicion)
    ) THEN
        RAISE EXCEPTION 'Las etapas anteriores deben completarse primero' USING ERRCODE = '23514';
    END IF;

    IF p_estado_nuevo = 'en_proceso' THEN
        v_diseno := estado_diseno(v_orden_id);
        IF v_diseno NOT IN ('aprobado', 'no_requerido') THEN
            RAISE EXCEPTION 'El diseño de la orden no está aprobado' USING ERRCODE = '23514';
        END IF;
    END IF;

    -- Solo al iniciar por primera vez: una etapa reanudada ya tenía sus materiales.
    IF v_etapa.estado = 'pendiente' AND p_estado_nuevo = 'en_proceso' THEN
        v_faltan := materiales_faltantes(p_etapa_id);
        IF cardinality(v_faltan) > 0 THEN
            RAISE EXCEPTION 'Faltan materiales: %', array_to_string(v_faltan, ', ') USING ERRCODE = '23514';
        END IF;
    END IF;

    UPDATE etapas_orden SET estado = p_estado_nuevo WHERE id = p_etapa_id;
    INSERT INTO historial_etapas (etapa_id, actor_id, estado_anterior, estado_nuevo, motivo, categoria)
    VALUES (p_etapa_id, p_actor_id, v_etapa.estado, p_estado_nuevo, nullif(btrim(p_motivo), ''),
            CASE WHEN p_estado_nuevo = 'pausada' THEN coalesce(p_categoria, 'otro') END)
    RETURNING id INTO v_evento_id;
    RETURN v_evento_id;
END;
$$;

CREATE OR REPLACE FUNCTION registrar_produccion(
    p_etapa_id bigint,
    p_actor_id bigint,
    p_buenas integer,
    p_merma integer,
    p_nota text DEFAULT NULL
) RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_etapa etapas_orden%ROWTYPE;
    v_rol text;
    v_total integer;
    v_buenas integer;
    v_limite integer;
    v_id bigint;
BEGIN
    SELECT * INTO v_etapa FROM etapas_orden WHERE id = p_etapa_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Etapa inexistente' USING ERRCODE = 'P0002';
    END IF;
    -- Mismo orden de bloqueo que cambiar_estado_etapa: orden y luego etapa.
    PERFORM 1 FROM ordenes_trabajo WHERE id = v_etapa.orden_id FOR UPDATE;
    SELECT * INTO v_etapa FROM etapas_orden WHERE id = p_etapa_id FOR UPDATE;

    SELECT r.codigo INTO v_rol FROM usuarios u JOIN roles r ON r.id = u.rol_id
    WHERE u.id = p_actor_id AND u.activo;
    IF NOT FOUND OR v_rol NOT IN ('operacion', 'coordinacion', 'administracion') THEN
        RAISE EXCEPTION 'Sin permiso para registrar producción' USING ERRCODE = '42501';
    END IF;
    IF v_rol = 'operacion' AND v_etapa.responsable_id IS DISTINCT FROM p_actor_id THEN
        RAISE EXCEPTION 'Etapa no asignada al usuario' USING ERRCODE = '42501';
    END IF;
    IF v_etapa.estado <> 'en_proceso' THEN
        RAISE EXCEPTION 'Solo se registra producción en una etapa en proceso' USING ERRCODE = '23514';
    END IF;
    IF coalesce(p_buenas, 0) < 0 OR coalesce(p_merma, 0) < 0 OR coalesce(p_buenas, 0) + coalesce(p_merma, 0) = 0 THEN
        RAISE EXCEPTION 'Indica unidades buenas o merma' USING ERRCODE = '23514';
    END IF;
    IF coalesce(p_merma, 0) > 0 AND nullif(btrim(p_nota), '') IS NULL THEN
        RAISE EXCEPTION 'La merma requiere una explicación' USING ERRCODE = '23514';
    END IF;

    SELECT coalesce(sum(cantidad), 0) INTO v_total FROM lineas_orden WHERE orden_id = v_etapa.orden_id;
    SELECT coalesce(sum(buenas), 0) INTO v_buenas FROM registros_produccion WHERE etapa_id = p_etapa_id;
    IF v_buenas + coalesce(p_buenas, 0) > v_total THEN
        RAISE EXCEPTION 'Las unidades buenas (%) superarían el total de la orden (%)',
            v_buenas + p_buenas, v_total USING ERRCODE = '23514';
    END IF;

    -- Traspaso parcial: no se producen más unidades buenas que las que entregó la etapa anterior.
    v_limite := unidades_recibidas(p_etapa_id);
    IF v_limite IS NOT NULL AND v_buenas + coalesce(p_buenas, 0) > v_limite THEN
        RAISE EXCEPTION 'Solo se han recibido % unidades de la etapa anterior', v_limite USING ERRCODE = '23514';
    END IF;

    INSERT INTO registros_produccion (etapa_id, actor_id, buenas, merma, nota)
    VALUES (p_etapa_id, p_actor_id, coalesce(p_buenas, 0), coalesce(p_merma, 0), nullif(btrim(p_nota), ''))
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;

CREATE OR REPLACE FUNCTION proteger_etapa_iniciada() RETURNS trigger
LANGUAGE plpgsql
SET search_path = kotoduo, pg_temp
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.estado <> 'pendiente' THEN
            RAISE EXCEPTION 'Solo se eliminan etapas pendientes' USING ERRCODE = '23514';
        END IF;
        RETURN OLD;
    END IF;
    IF OLD.estado <> 'pendiente' AND (
        NEW.actividad IS DISTINCT FROM OLD.actividad OR
        NEW.area_id IS DISTINCT FROM OLD.area_id OR
        NEW.posicion IS DISTINCT FROM OLD.posicion OR
        NEW.orden_id IS DISTINCT FROM OLD.orden_id OR
        NEW.en_paralelo IS DISTINCT FROM OLD.en_paralelo OR
        NEW.traspaso_parcial IS DISTINCT FROM OLD.traspaso_parcial
    ) THEN
        RAISE EXCEPTION 'Una etapa iniciada no cambia de actividad, área, posición ni forma de avance' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

------------------------------------------------------------------------------
-- Vista de seguimiento: con etapas en paralelo, la etapa "actual" es la detenida o la que avanza,
-- y "después" es la primera etapa que no corre en paralelo con ella.
------------------------------------------------------------------------------
CREATE OR REPLACE VIEW resumen_ordenes AS
SELECT o.id, o.codigo, o.cliente, o.descripcion, o.fecha_compromiso, o.creada_en,
    t.nombre AS tipo_trabajo,
    CASE
        WHEN o.cierre IS NOT NULL THEN o.cierre
        WHEN NOT EXISTS (SELECT 1 FROM etapas_orden e WHERE e.orden_id = o.id) THEN 'sin_planificar'
        WHEN siguiente.id IS NULL THEN 'completada'
        ELSE siguiente.estado
    END AS estado,
    estado_diseno(o.id) AS estado_diseno,
    siguiente.id AS etapa_actual_id,
    siguiente.actividad AS actividad_actual,
    siguiente.area_id AS area_actual_id,
    a.nombre AS area_actual,
    siguiente.responsable_id AS responsable_actual_id,
    u.nombre AS responsable_actual,
    proxima.actividad AS siguiente_actividad,
    pa.nombre AS siguiente_area,
    avance.completadas,
    avance.total,
    o.prioridad,
    o.cierre,
    o.cerrada_en,
    o.motivo_cierre,
    detencion.motivo AS motivo_detencion,
    detencion.categoria AS categoria_detencion,
    detencion.ocurrido_en AS detenida_desde
FROM ordenes_trabajo o
LEFT JOIN tipos_trabajo t ON t.id = o.tipo_trabajo_id
LEFT JOIN LATERAL (
    SELECT e.id, e.posicion, e.actividad, e.area_id, e.estado, e.responsable_id
    FROM etapas_orden e
    WHERE e.orden_id = o.id AND e.estado <> 'completada'
    -- Con etapas en paralelo puede haber varias abiertas: manda la detenida, luego la que avanza.
    ORDER BY (e.estado = 'pausada') DESC, (e.estado = 'en_proceso') DESC, e.posicion LIMIT 1
) siguiente ON true
LEFT JOIN areas a ON a.id = siguiente.area_id
LEFT JOIN usuarios u ON u.id = siguiente.responsable_id
LEFT JOIN LATERAL (
    SELECT e.actividad, e.area_id FROM etapas_orden e
    WHERE e.orden_id = o.id AND e.posicion > siguiente.posicion AND NOT e.en_paralelo
    ORDER BY e.posicion LIMIT 1
) proxima ON true
LEFT JOIN areas pa ON pa.id = proxima.area_id
CROSS JOIN LATERAL (
    SELECT count(*) FILTER (WHERE e.estado = 'completada')::int AS completadas,
           count(*)::int AS total
    FROM etapas_orden e WHERE e.orden_id = o.id
) avance
LEFT JOIN LATERAL (
    SELECT h.motivo, h.categoria, h.ocurrido_en FROM historial_etapas h
    WHERE siguiente.estado = 'pausada' AND h.etapa_id = siguiente.id AND h.estado_nuevo = 'pausada'
    ORDER BY h.ocurrido_en DESC LIMIT 1
) detencion ON true;

------------------------------------------------------------------------------
-- Privilegios de la aplicación
------------------------------------------------------------------------------
REVOKE ALL ON FUNCTION cambiar_estado_etapa(bigint, text, bigint, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION registrar_produccion(bigint, bigint, integer, integer, text) FROM PUBLIC;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kotoduo_app') THEN
        GRANT EXECUTE ON FUNCTION kotoduo.adjuntar_archivo_diseno(bigint, bigint, text, text, bytea, bytea) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.inicio_grupo(bigint, integer) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.unidades_recibidas(bigint) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.motivo_espera(bigint) TO kotoduo_app;
        GRANT SELECT ON ALL TABLES IN SCHEMA kotoduo TO kotoduo_app;
        GRANT UPDATE (en_paralelo, traspaso_parcial) ON kotoduo.etapas_orden TO kotoduo_app;
        -- 2. Rutas modelo: administración crea y edita tipos de trabajo; las órdenes ya creadas
        --    conservan la ruta que copiaron.
        GRANT INSERT, UPDATE (nombre, requiere_diseno, activo) ON kotoduo.tipos_trabajo TO kotoduo_app;
        GRANT INSERT, DELETE ON kotoduo.plantilla_etapas TO kotoduo_app;
        GRANT USAGE ON ALL SEQUENCES IN SCHEMA kotoduo TO kotoduo_app;
    END IF;
END
$$;

COMMIT;
