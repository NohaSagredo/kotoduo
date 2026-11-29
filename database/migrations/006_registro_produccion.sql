-- Kotoduo · Migración 006
-- Registro de producción por etapa: unidades buenas y merma
-- ("Registrar producción" / "Registrar merma"). Permite ver el avance real de una etapa
-- y cuánto material se pierde, sin depender de la memoria de la encargada.
BEGIN;

SET LOCAL search_path = kotoduo, pg_temp;

CREATE TABLE registros_produccion (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    etapa_id bigint NOT NULL REFERENCES etapas_orden(id) ON DELETE RESTRICT,
    actor_id bigint NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    buenas integer NOT NULL DEFAULT 0 CHECK (buenas >= 0 AND buenas <= 100000),
    merma integer NOT NULL DEFAULT 0 CHECK (merma >= 0 AND merma <= 100000),
    nota text CHECK (nota IS NULL OR (btrim(nota) <> '' AND char_length(nota) <= 300)),
    ocurrido_en timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (buenas + merma > 0),
    -- La merma siempre se explica (rotura de hilo, mancha, error de diseño…).
    CHECK (merma = 0 OR nota IS NOT NULL)
);
CREATE INDEX registros_produccion_etapa_idx ON registros_produccion (etapa_id, ocurrido_en);
CREATE INDEX registros_produccion_actor_idx ON registros_produccion (actor_id);

CREATE TRIGGER registros_produccion_solo_insercion
    BEFORE UPDATE OR DELETE ON registros_produccion
    FOR EACH ROW EXECUTE FUNCTION impedir_modificacion();

CREATE FUNCTION registrar_produccion(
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
        RAISE EXCEPTION 'Indique unidades buenas o merma' USING ERRCODE = '23514';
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

    INSERT INTO registros_produccion (etapa_id, actor_id, buenas, merma, nota)
    VALUES (p_etapa_id, p_actor_id, coalesce(p_buenas, 0), coalesce(p_merma, 0), nullif(btrim(p_nota), ''))
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;

-- Permisos: la aplicación lee y registra solo mediante la función.
REVOKE ALL ON FUNCTION registrar_produccion(bigint, bigint, integer, integer, text) FROM PUBLIC;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kotoduo_app') THEN
        GRANT SELECT ON kotoduo.registros_produccion TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.registrar_produccion(bigint, bigint, integer, integer, text) TO kotoduo_app;
    END IF;
END
$$;

COMMIT;
