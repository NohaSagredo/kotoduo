-- Kotoduo · Migración 009 (versión 1.2.2)
-- Quién puede cambiar los materiales de una orden, y cuándo.
--
--   · Marcar un material como disponible (o de nuevo como faltante) lo hacen solo coordinación y
--     administración: es lo que desbloquea una etapa, y confirma que el insumo está en el taller.
--   · Ventas agrega o quita materiales solo mientras la orden no empieza producción (al tomar el
--     pedido sabe, por ejemplo, que el cliente trae sus poleras); siempre quedan como "falta".
--   · Coordinación y administración agregan o quitan materiales de una etapa que todavía no comienza.
--     Un material general ("para iniciar la orden") pertenece a la primera etapa.
--
-- La aplicación ya no escribe directo en materiales_orden: lo hace con estas funciones, que validan
-- el perfil del usuario aunque la API tuviera un error (mismo criterio que diseño y producción).
--
-- En una instalación existente se aplica una sola vez, con el propietario del esquema:
--   docker compose exec -T db psql -U kotoduo -d kotoduo -v ON_ERROR_STOP=1 < database/migrations/009_permisos_materiales.sql
BEGIN;

SET LOCAL search_path = kotoduo, pg_temp;

-- Perfil activo del usuario (NULL si no existe o está desactivado).
CREATE FUNCTION rol_activo(p_usuario_id bigint) RETURNS text
LANGUAGE sql STABLE
SET search_path = kotoduo, pg_temp
AS $$
    SELECT r.codigo FROM usuarios u JOIN roles r ON r.id = u.rol_id WHERE u.id = p_usuario_id AND u.activo;
$$;

-- ¿Ya comenzó la etapa a la que pertenece un material? (general = primera etapa de la orden)
CREATE FUNCTION etapa_material_iniciada(p_orden_id bigint, p_etapa_id bigint) RETURNS boolean
LANGUAGE sql STABLE
SET search_path = kotoduo, pg_temp
AS $$
    SELECT coalesce((
        SELECT e.estado <> 'pendiente' FROM etapas_orden e
        WHERE e.orden_id = p_orden_id
          AND (e.id = p_etapa_id
               OR (p_etapa_id IS NULL AND e.posicion = (SELECT min(posicion) FROM etapas_orden WHERE orden_id = p_orden_id)))
        LIMIT 1), false);
$$;

-- Valida que el usuario pueda agregar o quitar un material de esa orden y etapa.
CREATE FUNCTION validar_cambio_material(p_actor_id bigint, p_orden_id bigint, p_etapa_id bigint) RETURNS text
LANGUAGE plpgsql
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_rol text := rol_activo(p_actor_id);
BEGIN
    IF v_rol IS NULL OR v_rol NOT IN ('ventas', 'coordinacion', 'administracion') THEN
        RAISE EXCEPTION 'Tu perfil no puede cambiar los materiales' USING ERRCODE = '42501';
    END IF;
    PERFORM 1 FROM ordenes_trabajo WHERE id = p_orden_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Orden inexistente' USING ERRCODE = 'P0002';
    END IF;
    IF v_rol = 'ventas'
       AND EXISTS (SELECT 1 FROM etapas_orden WHERE orden_id = p_orden_id AND estado <> 'pendiente') THEN
        RAISE EXCEPTION 'La producción ya comenzó: los materiales los ajusta coordinación' USING ERRCODE = '42501';
    END IF;
    IF etapa_material_iniciada(p_orden_id, p_etapa_id) THEN
        RAISE EXCEPTION 'Esa etapa ya comenzó: sus materiales no se modifican' USING ERRCODE = '23514';
    END IF;
    RETURN v_rol;
END;
$$;

CREATE FUNCTION agregar_material(
    p_orden_id bigint,
    p_actor_id bigint,
    p_etapa_id bigint,
    p_descripcion text,
    p_cantidad text,
    p_disponible boolean DEFAULT false
) RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_rol text := validar_cambio_material(p_actor_id, p_orden_id, p_etapa_id);
    v_id bigint;
BEGIN
    IF p_disponible AND v_rol = 'ventas' THEN
        RAISE EXCEPTION 'Solo coordinación marca un material como disponible' USING ERRCODE = '42501';
    END IF;
    INSERT INTO materiales_orden (orden_id, etapa_id, descripcion, cantidad, disponible, actualizado_por)
    VALUES (p_orden_id, p_etapa_id, btrim(p_descripcion), nullif(btrim(p_cantidad), ''), p_disponible, p_actor_id)
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;

CREATE FUNCTION marcar_material(p_material_id bigint, p_actor_id bigint, p_disponible boolean) RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
BEGIN
    IF coalesce(rol_activo(p_actor_id), '') NOT IN ('coordinacion', 'administracion') THEN
        RAISE EXCEPTION 'Solo coordinación marca un material como disponible' USING ERRCODE = '42501';
    END IF;
    UPDATE materiales_orden SET disponible = p_disponible, actualizado_por = p_actor_id, actualizado_en = now()
    WHERE id = p_material_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Material no encontrado' USING ERRCODE = 'P0002';
    END IF;
END;
$$;

CREATE FUNCTION quitar_material(p_material_id bigint, p_actor_id bigint) RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_material materiales_orden%ROWTYPE;
BEGIN
    SELECT * INTO v_material FROM materiales_orden WHERE id = p_material_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Material no encontrado' USING ERRCODE = 'P0002';
    END IF;
    PERFORM validar_cambio_material(p_actor_id, v_material.orden_id, v_material.etapa_id);
    DELETE FROM materiales_orden WHERE id = p_material_id;
END;
$$;

------------------------------------------------------------------------------
-- Privilegios de la aplicación: lee la tabla y escribe solo mediante las funciones
------------------------------------------------------------------------------
REVOKE ALL ON FUNCTION validar_cambio_material(bigint, bigint, bigint) FROM PUBLIC;
REVOKE ALL ON FUNCTION agregar_material(bigint, bigint, bigint, text, text, boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION marcar_material(bigint, bigint, boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION quitar_material(bigint, bigint) FROM PUBLIC;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kotoduo_app') THEN
        REVOKE INSERT, UPDATE, DELETE ON kotoduo.materiales_orden FROM kotoduo_app;
        GRANT SELECT ON kotoduo.materiales_orden TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.agregar_material(bigint, bigint, bigint, text, text, boolean) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.marcar_material(bigint, bigint, boolean) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.quitar_material(bigint, bigint) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.etapa_material_iniciada(bigint, bigint) TO kotoduo_app;
    END IF;
END
$$;

COMMIT;
