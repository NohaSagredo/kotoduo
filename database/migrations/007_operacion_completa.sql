-- Kotoduo · Migración 007
-- Completa la lógica de negocio que el taller necesita para trabajar a diario:
--   1. archivos de diseño (imagen o PDF) por versión, con SHA-256;
--   2. prioridad de la orden (normal / urgente);
--   3. cierre de la orden: entregada o anulada (con motivo); una orden cerrada no cambia;
--   4. notas de la orden (reemplazan los mensajes sueltos por WhatsApp);
--   5. materiales e insumos por orden o etapa, que bloquean el inicio si faltan;
--   6. categoría del motivo de detención;
--   7. productos editables mientras la producción no comienza.
BEGIN;

SET LOCAL search_path = kotoduo, pg_temp;

------------------------------------------------------------------------------
-- 2 y 3. Prioridad y cierre de la orden
------------------------------------------------------------------------------
ALTER TABLE ordenes_trabajo
    ADD COLUMN prioridad text NOT NULL DEFAULT 'normal' CHECK (prioridad IN ('normal', 'urgente')),
    ADD COLUMN cierre text CHECK (cierre IN ('entregada', 'anulada')),
    ADD COLUMN cerrada_en timestamptz,
    ADD COLUMN cerrada_por bigint REFERENCES usuarios(id) ON DELETE RESTRICT,
    ADD COLUMN motivo_cierre text CHECK (motivo_cierre IS NULL OR (btrim(motivo_cierre) <> '' AND char_length(motivo_cierre) <= 300)),
    -- Un cierre siempre deja fecha y autor; una anulación siempre explica por qué.
    ADD CONSTRAINT ordenes_cierre_completo CHECK ((cierre IS NULL) = (cerrada_en IS NULL) AND (cierre IS NULL) = (cerrada_por IS NULL)),
    ADD CONSTRAINT ordenes_anulacion_motivo CHECK (cierre IS DISTINCT FROM 'anulada' OR motivo_cierre IS NOT NULL);
CREATE INDEX ordenes_cerrada_por_idx ON ordenes_trabajo (cerrada_por);
CREATE INDEX ordenes_abiertas_idx ON ordenes_trabajo (prioridad, fecha_compromiso) WHERE cierre IS NULL;

-- Una orden cerrada es definitiva: no se edita ni se reabre.
CREATE FUNCTION proteger_orden_cerrada() RETURNS trigger
LANGUAGE plpgsql
SET search_path = kotoduo, pg_temp
AS $$
BEGIN
    IF OLD.cierre IS NOT NULL THEN
        RAISE EXCEPTION 'La orden está % y ya no se modifica', OLD.cierre USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER ordenes_proteger_cerrada
    BEFORE UPDATE ON ordenes_trabajo
    FOR EACH ROW EXECUTE FUNCTION proteger_orden_cerrada();

-- Nada que dependa de la orden cambia después del cierre (etapas, producción, diseños, productos, materiales).
CREATE FUNCTION impedir_si_orden_cerrada() RETURNS trigger
LANGUAGE plpgsql
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_orden bigint;
    v_cierre text;
BEGIN
    IF TG_TABLE_NAME = 'registros_produccion' THEN
        SELECT orden_id INTO v_orden FROM etapas_orden WHERE id = NEW.etapa_id;
    ELSIF TG_TABLE_NAME = 'archivos_diseno' THEN
        SELECT orden_id INTO v_orden FROM disenos WHERE id = NEW.diseno_id;
    ELSIF TG_OP = 'DELETE' THEN
        v_orden := OLD.orden_id;
    ELSE
        v_orden := NEW.orden_id;
    END IF;
    SELECT cierre INTO v_cierre FROM ordenes_trabajo WHERE id = v_orden;
    IF v_cierre IS NOT NULL THEN
        RAISE EXCEPTION 'La orden está % y ya no se modifica', v_cierre USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER etapas_orden_cerrada BEFORE INSERT OR UPDATE OR DELETE ON etapas_orden
    FOR EACH ROW EXECUTE FUNCTION impedir_si_orden_cerrada();
CREATE TRIGGER lineas_orden_cerrada BEFORE INSERT OR UPDATE OR DELETE ON lineas_orden
    FOR EACH ROW EXECUTE FUNCTION impedir_si_orden_cerrada();
CREATE TRIGGER disenos_orden_cerrada BEFORE INSERT OR UPDATE ON disenos
    FOR EACH ROW EXECUTE FUNCTION impedir_si_orden_cerrada();
CREATE TRIGGER produccion_orden_cerrada BEFORE INSERT ON registros_produccion
    FOR EACH ROW EXECUTE FUNCTION impedir_si_orden_cerrada();

CREATE FUNCTION cerrar_orden(
    p_orden_id bigint,
    p_cierre text,
    p_actor_id bigint,
    p_motivo text DEFAULT NULL
) RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_rol text;
    v_orden ordenes_trabajo%ROWTYPE;
BEGIN
    SELECT r.codigo INTO v_rol FROM usuarios u JOIN roles r ON r.id = u.rol_id
    WHERE u.id = p_actor_id AND u.activo;
    SELECT * INTO v_orden FROM ordenes_trabajo WHERE id = p_orden_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Orden inexistente' USING ERRCODE = 'P0002';
    END IF;
    IF v_orden.cierre IS NOT NULL THEN
        RAISE EXCEPTION 'La orden ya está %', v_orden.cierre USING ERRCODE = '23514';
    END IF;

    IF p_cierre = 'entregada' THEN
        IF v_rol IS NULL OR v_rol NOT IN ('administracion', 'coordinacion', 'ventas') THEN
            RAISE EXCEPTION 'Sin permiso para registrar la entrega' USING ERRCODE = '42501';
        END IF;
        IF NOT EXISTS (SELECT 1 FROM etapas_orden WHERE orden_id = p_orden_id)
           OR EXISTS (SELECT 1 FROM etapas_orden WHERE orden_id = p_orden_id AND estado <> 'completada') THEN
            RAISE EXCEPTION 'Solo se entrega una orden con todas sus etapas completadas' USING ERRCODE = '23514';
        END IF;
    ELSIF p_cierre = 'anulada' THEN
        IF v_rol IS NULL OR v_rol NOT IN ('administracion', 'coordinacion') THEN
            RAISE EXCEPTION 'Solo coordinación o administración anulan órdenes' USING ERRCODE = '42501';
        END IF;
        IF nullif(btrim(p_motivo), '') IS NULL THEN
            RAISE EXCEPTION 'La anulación requiere un motivo' USING ERRCODE = '23514';
        END IF;
    ELSE
        RAISE EXCEPTION 'Cierre no válido' USING ERRCODE = '23514';
    END IF;

    UPDATE ordenes_trabajo
    SET cierre = p_cierre, cerrada_en = now(), cerrada_por = p_actor_id, motivo_cierre = nullif(btrim(p_motivo), '')
    WHERE id = p_orden_id;
END;
$$;

------------------------------------------------------------------------------
-- 1. Archivos de diseño: la imagen o PDF que el operario y diseño necesitan ver
------------------------------------------------------------------------------
CREATE TABLE archivos_diseno (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    diseno_id bigint NOT NULL REFERENCES disenos(id) ON DELETE RESTRICT,
    nombre text NOT NULL CHECK (btrim(nombre) <> '' AND char_length(nombre) <= 120),
    tipo_mime text NOT NULL CHECK (tipo_mime IN ('image/png', 'image/jpeg', 'image/webp', 'application/pdf')),
    tamano integer NOT NULL CHECK (tamano BETWEEN 1 AND 5242880),
    -- Huella calculada por la BD: permite comprobar que el archivo aprobado es el que se produce.
    sha256 bytea NOT NULL CHECK (octet_length(sha256) = 32),
    contenido bytea NOT NULL,
    subido_por bigint NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    subido_en timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (octet_length(contenido) = tamano)
);
CREATE INDEX archivos_diseno_diseno_idx ON archivos_diseno (diseno_id, id);
CREATE INDEX archivos_diseno_subido_por_idx ON archivos_diseno (subido_por);
CREATE TRIGGER archivos_diseno_solo_insercion
    BEFORE UPDATE OR DELETE ON archivos_diseno
    FOR EACH ROW EXECUTE FUNCTION impedir_modificacion();
CREATE TRIGGER archivos_orden_cerrada BEFORE INSERT ON archivos_diseno
    FOR EACH ROW EXECUTE FUNCTION impedir_si_orden_cerrada();

CREATE FUNCTION adjuntar_archivo_diseno(
    p_diseno_id bigint,
    p_actor_id bigint,
    p_nombre text,
    p_tipo_mime text,
    p_contenido bytea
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
    INSERT INTO archivos_diseno (diseno_id, nombre, tipo_mime, tamano, sha256, contenido, subido_por)
    VALUES (p_diseno_id, btrim(p_nombre), p_tipo_mime, octet_length(p_contenido), sha256(p_contenido),
            p_contenido, p_actor_id)
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;

------------------------------------------------------------------------------
-- 4. Notas de la orden
------------------------------------------------------------------------------
CREATE TABLE notas_orden (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    orden_id bigint NOT NULL REFERENCES ordenes_trabajo(id) ON DELETE RESTRICT,
    autor_id bigint NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    texto text NOT NULL CHECK (btrim(texto) <> '' AND char_length(texto) <= 500),
    creada_en timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX notas_orden_orden_idx ON notas_orden (orden_id, creada_en);
CREATE INDEX notas_orden_autor_idx ON notas_orden (autor_id);
CREATE TRIGGER notas_solo_insercion
    BEFORE UPDATE OR DELETE ON notas_orden
    FOR EACH ROW EXECUTE FUNCTION impedir_modificacion();

------------------------------------------------------------------------------
-- 5. Materiales e insumos
--    Con etapa: se necesitan para iniciar esa etapa.
--    Sin etapa (generales): se necesitan para iniciar la primera etapa de la orden.
------------------------------------------------------------------------------
CREATE TABLE materiales_orden (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    orden_id bigint NOT NULL REFERENCES ordenes_trabajo(id) ON DELETE RESTRICT,
    etapa_id bigint REFERENCES etapas_orden(id) ON DELETE CASCADE,
    descripcion text NOT NULL CHECK (btrim(descripcion) <> '' AND char_length(descripcion) <= 120),
    cantidad text CHECK (cantidad IS NULL OR (btrim(cantidad) <> '' AND char_length(cantidad) <= 40)),
    disponible boolean NOT NULL DEFAULT false,
    actualizado_por bigint NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    actualizado_en timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX materiales_orden_orden_idx ON materiales_orden (orden_id);
CREATE INDEX materiales_orden_etapa_idx ON materiales_orden (etapa_id);
CREATE INDEX materiales_orden_actualizado_por_idx ON materiales_orden (actualizado_por);
CREATE TRIGGER materiales_orden_cerrada BEFORE INSERT OR UPDATE OR DELETE ON materiales_orden
    FOR EACH ROW EXECUTE FUNCTION impedir_si_orden_cerrada();

-- El material asociado a una etapa debe pertenecer a la misma orden.
CREATE FUNCTION material_misma_orden() RETURNS trigger
LANGUAGE plpgsql
SET search_path = kotoduo, pg_temp
AS $$
BEGIN
    IF NEW.etapa_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM etapas_orden WHERE id = NEW.etapa_id AND orden_id = NEW.orden_id) THEN
        RAISE EXCEPTION 'La etapa no pertenece a la orden' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER materiales_misma_orden BEFORE INSERT OR UPDATE ON materiales_orden
    FOR EACH ROW EXECUTE FUNCTION material_misma_orden();

-- Materiales que faltan para iniciar una etapa.
CREATE FUNCTION materiales_faltantes(p_etapa_id bigint) RETURNS text[]
LANGUAGE sql STABLE
SET search_path = kotoduo, pg_temp
AS $$
    SELECT coalesce(array_agg(m.descripcion ORDER BY m.id), '{}')
    FROM etapas_orden e
    JOIN materiales_orden m ON m.orden_id = e.orden_id
    WHERE e.id = p_etapa_id AND NOT m.disponible
      AND (m.etapa_id = e.id
           OR (m.etapa_id IS NULL
               AND e.posicion = (SELECT min(posicion) FROM etapas_orden WHERE orden_id = e.orden_id)));
$$;

------------------------------------------------------------------------------
-- 7. Productos: se corrigen mientras ninguna etapa haya comenzado
------------------------------------------------------------------------------
CREATE FUNCTION proteger_lineas_iniciadas() RETURNS trigger
LANGUAGE plpgsql
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_orden bigint;
BEGIN
    IF TG_OP = 'DELETE' THEN
        v_orden := OLD.orden_id;
    ELSE
        v_orden := NEW.orden_id;
    END IF;
    IF EXISTS (SELECT 1 FROM etapas_orden WHERE orden_id = v_orden AND estado <> 'pendiente') THEN
        RAISE EXCEPTION 'La producción ya comenzó: los productos no se modifican' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER lineas_proteger_iniciadas BEFORE INSERT OR UPDATE OR DELETE ON lineas_orden
    FOR EACH ROW EXECUTE FUNCTION proteger_lineas_iniciadas();

------------------------------------------------------------------------------
-- 6. Categoría de la detención y nuevas reglas de inicio
------------------------------------------------------------------------------
ALTER TABLE historial_etapas
    ADD COLUMN categoria text CHECK (categoria IN ('insumos', 'maquina', 'diseno', 'personal', 'calidad', 'otro'));

DROP FUNCTION cambiar_estado_etapa(bigint, text, bigint, text);
CREATE FUNCTION cambiar_estado_etapa(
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

    IF p_estado_nuevo = 'en_proceso' AND EXISTS (
        SELECT 1 FROM etapas_orden
        WHERE orden_id = v_orden_id AND posicion < v_etapa.posicion AND estado <> 'completada'
    ) THEN
        RAISE EXCEPTION 'Existen etapas anteriores sin completar' USING ERRCODE = '23514';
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

------------------------------------------------------------------------------
-- Vista de seguimiento: agrega prioridad, cierre y datos de la detención.
-- CREATE OR REPLACE conserva los privilegios; las columnas nuevas van al final.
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
    ORDER BY e.posicion LIMIT 1
) siguiente ON true
LEFT JOIN areas a ON a.id = siguiente.area_id
LEFT JOIN usuarios u ON u.id = siguiente.responsable_id
LEFT JOIN LATERAL (
    SELECT e.actividad, e.area_id FROM etapas_orden e
    WHERE e.orden_id = o.id AND e.posicion > siguiente.posicion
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
REVOKE ALL ON FUNCTION cerrar_orden(bigint, text, bigint, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION adjuntar_archivo_diseno(bigint, bigint, text, text, bytea) FROM PUBLIC;
REVOKE ALL ON FUNCTION cambiar_estado_etapa(bigint, text, bigint, text, text) FROM PUBLIC;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kotoduo_app') THEN
        GRANT UPDATE (prioridad) ON kotoduo.ordenes_trabajo TO kotoduo_app;
        GRANT UPDATE (producto, cantidad, especificaciones), DELETE ON kotoduo.lineas_orden TO kotoduo_app;
        GRANT SELECT ON kotoduo.archivos_diseno TO kotoduo_app;            -- escritura solo vía función
        GRANT SELECT, INSERT ON kotoduo.notas_orden TO kotoduo_app;
        GRANT SELECT, INSERT, DELETE, UPDATE (disponible, actualizado_por, actualizado_en)
            ON kotoduo.materiales_orden TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.cambiar_estado_etapa(bigint, text, bigint, text, text) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.cerrar_orden(bigint, text, bigint, text) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.adjuntar_archivo_diseno(bigint, bigint, text, text, bytea) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.materiales_faltantes(bigint) TO kotoduo_app;
        GRANT USAGE ON ALL SEQUENCES IN SCHEMA kotoduo TO kotoduo_app;
    END IF;
END
$$;

COMMIT;
