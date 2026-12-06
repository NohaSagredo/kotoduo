-- Kotoduo · Migración 011 (versión 1.7.0)
-- Qué se puede hacer con una etapa, decidido en un solo lugar (docs/adr/0001-reglas-en-postgresql.md).
--
--   · impedimento_etapa(): la primera razón por la que una etapa no puede pasar a un estado. La usan
--     cambiar_estado_etapa() para rechazar y las dos funciones de abajo para avisar: lo que la pantalla
--     ofrece y lo que la base acepta salen de las mismas comprobaciones y con el mismo mensaje.
--   · etapa_disponible(): le toca según la ruta (sin espera). Antes estaba copiada en tres consultas.
--   · bloqueo_etapa(): lo que impide iniciar (o reanudar) una etapa disponible: diseño sin aprobar o
--     materiales faltantes. Es de la etapa, no de quien la mira.
--   · acciones_etapa(): lo que una persona puede hacer con la etapa (iniciar, reanudar, completar, registrar,
--     detener) y, si algo lo impide por ahora, con qué mensaje.
--
-- En una instalación existente se aplica una sola vez, con el propietario del esquema (desplegar.sh lo hace solo).
BEGIN;

SET LOCAL search_path = kotoduo, pg_temp;

-- Primera razón por la que la etapa no puede pasar a p_estado_nuevo (todas NULL = puede).
-- Con p_actor_id NULL no se revisan los permisos: sirve para saber si la etapa misma está bloqueada.
-- causa: inexistente | permiso | cerrada | transicion | espera | anteriores | diseno | materiales
CREATE FUNCTION impedimento_etapa(p_etapa_id bigint, p_estado_nuevo text, p_actor_id bigint,
                                  OUT causa text, OUT mensaje text, OUT codigo text)
LANGUAGE plpgsql STABLE
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_etapa etapas_orden%ROWTYPE;
    v_rol text;
    v_cierre text;
    v_espera text;
    v_faltan text[];
BEGIN
    SELECT * INTO v_etapa FROM etapas_orden WHERE id = p_etapa_id;
    IF NOT FOUND THEN
        causa := 'inexistente'; mensaje := 'Etapa inexistente'; codigo := 'P0002'; RETURN;
    END IF;
    IF p_actor_id IS NOT NULL THEN
        IF NOT tiene_capacidad(p_actor_id, 'operar_etapas') THEN
            v_rol := rol_activo(p_actor_id);
            causa := 'permiso'; codigo := '42501';
            mensaje := CASE WHEN v_rol IS NULL THEN 'Usuario inexistente o inactivo'
                            ELSE format('El rol %s no actualiza etapas', v_rol) END;
            RETURN;
        END IF;
        IF v_etapa.responsable_id IS DISTINCT FROM p_actor_id AND NOT tiene_capacidad(p_actor_id, 'operar_cualquier_etapa') THEN
            causa := 'permiso'; mensaje := 'Etapa no asignada al usuario'; codigo := '42501'; RETURN;
        END IF;
    END IF;
    SELECT cierre INTO v_cierre FROM ordenes_trabajo WHERE id = v_etapa.orden_id;
    IF v_cierre IS NOT NULL THEN
        causa := 'cerrada'; mensaje := format('La orden está %s y ya no se modifica', v_cierre); codigo := '23514'; RETURN;
    END IF;
    IF p_estado_nuevo IS NULL OR NOT (
        (v_etapa.estado = 'pendiente' AND p_estado_nuevo = 'en_proceso') OR
        (v_etapa.estado = 'en_proceso' AND p_estado_nuevo IN ('pausada', 'completada')) OR
        (v_etapa.estado = 'pausada' AND p_estado_nuevo = 'en_proceso')
    ) THEN
        causa := 'transicion'; codigo := '23514';
        mensaje := format('Transición no permitida: %s -> %s', v_etapa.estado, p_estado_nuevo); RETURN;
    END IF;
    -- Orden de la ruta: secuencial, salvo etapas en paralelo o con traspaso parcial.
    IF p_estado_nuevo = 'en_proceso' AND v_etapa.estado = 'pendiente' THEN
        v_espera := motivo_espera(p_etapa_id);
        IF v_espera IS NOT NULL THEN
            causa := 'espera'; mensaje := v_espera; codigo := '23514'; RETURN;
        END IF;
    END IF;
    -- Con traspaso parcial una etapa empieza antes, pero no termina antes que las anteriores.
    IF p_estado_nuevo = 'completada' AND EXISTS (
        SELECT 1 FROM etapas_orden
        WHERE orden_id = v_etapa.orden_id AND estado <> 'completada'
          AND posicion < inicio_grupo(v_etapa.orden_id, v_etapa.posicion)
    ) THEN
        causa := 'anteriores'; mensaje := 'Las etapas anteriores deben completarse primero'; codigo := '23514'; RETURN;
    END IF;
    IF p_estado_nuevo = 'en_proceso' AND estado_diseno(v_etapa.orden_id) NOT IN ('aprobado', 'no_requerido') THEN
        causa := 'diseno'; mensaje := 'El diseño de esta orden aún no está aprobado'; codigo := '23514'; RETURN;
    END IF;
    -- Solo al iniciar por primera vez: una etapa reanudada ya tenía sus materiales.
    IF v_etapa.estado = 'pendiente' AND p_estado_nuevo = 'en_proceso' THEN
        v_faltan := materiales_faltantes(p_etapa_id);
        IF cardinality(v_faltan) > 0 THEN
            causa := 'materiales'; mensaje := 'Faltan materiales: ' || array_to_string(v_faltan, ', '); codigo := '23514'; RETURN;
        END IF;
    END IF;
END;
$$;

-- Le toca según la ruta: no está completada y ya empezó, o puede empezar (sin espera).
CREATE FUNCTION etapa_disponible(p_etapa_id bigint) RETURNS boolean
LANGUAGE sql STABLE
SET search_path = kotoduo, pg_temp
AS $$
    SELECT e.estado <> 'completada' AND (e.estado <> 'pendiente' OR motivo_espera(e.id) IS NULL)
    FROM etapas_orden e WHERE e.id = p_etapa_id;
$$;

-- Bloqueo de una etapa disponible que espera iniciar o reanudar: {"causa": "diseno"|"materiales", "mensaje": …} o NULL.
CREATE FUNCTION bloqueo_etapa(p_etapa_id bigint) RETURNS jsonb
LANGUAGE sql STABLE
SET search_path = kotoduo, pg_temp
AS $$
    SELECT CASE WHEN i.causa IN ('diseno', 'materiales') THEN jsonb_build_object('causa', i.causa, 'mensaje', i.mensaje) END
    FROM etapas_orden e, LATERAL impedimento_etapa(e.id, 'en_proceso', NULL) i
    WHERE e.id = p_etapa_id AND e.estado IN ('pendiente', 'pausada');
$$;

-- Lo que p_actor_id puede hacer con la etapa en su estado actual, en el orden en que la pantalla lo muestra:
-- [{"accion": "iniciar", "impedimento": null | "Faltan materiales: …"}, …]. Una acción sin permiso (o con la orden
-- cerrada) no aparece; una con impedimento aparece con el mismo mensaje con que cambiar_estado_etapa() la rechaza.
-- Registrar producción pide lo mismo que detener: permiso sobre la etapa en proceso y orden abierta.
CREATE FUNCTION acciones_etapa(p_etapa_id bigint, p_actor_id bigint) RETURNS jsonb
LANGUAGE plpgsql STABLE
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_estado text;
    v_lista jsonb := '[]';
    r record;
    i record;
BEGIN
    SELECT estado INTO v_estado FROM etapas_orden WHERE id = p_etapa_id;
    FOR r IN SELECT * FROM (VALUES ('iniciar', 'pendiente', 'en_proceso', 1), ('reanudar', 'pausada', 'en_proceso', 2),
                                   ('completar', 'en_proceso', 'completada', 3), ('registrar', 'en_proceso', 'pausada', 4),
                                   ('detener', 'en_proceso', 'pausada', 5)) v(accion, desde, hacia, n)
             WHERE v.desde = v_estado ORDER BY v.n LOOP
        SELECT * INTO i FROM impedimento_etapa(p_etapa_id, r.hacia, p_actor_id);
        CONTINUE WHEN i.causa IN ('inexistente', 'permiso', 'cerrada', 'transicion');
        v_lista := v_lista || jsonb_build_array(jsonb_build_object('accion', r.accion, 'impedimento', i.mensaje));
    END LOOP;
    RETURN v_lista;
END;
$$;

-- cambiar_estado_etapa() rechaza con las mismas comprobaciones y el mismo mensaje que se avisan en pantalla.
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
    v_anterior text;
    v_evento_id bigint;
    v_imp record;
BEGIN
    SELECT orden_id INTO v_orden_id FROM etapas_orden WHERE id = p_etapa_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Etapa inexistente' USING ERRCODE = 'P0002';
    END IF;
    -- El mismo orden de bloqueo serializa las transiciones de una orden.
    PERFORM 1 FROM ordenes_trabajo WHERE id = v_orden_id FOR UPDATE;
    SELECT estado INTO v_anterior FROM etapas_orden WHERE id = p_etapa_id FOR UPDATE;

    SELECT * INTO v_imp FROM impedimento_etapa(p_etapa_id, p_estado_nuevo, p_actor_id);
    IF v_imp.causa IS NOT NULL THEN
        RAISE EXCEPTION USING MESSAGE = v_imp.mensaje, ERRCODE = v_imp.codigo;
    END IF;
    IF p_estado_nuevo = 'pausada' AND nullif(btrim(p_motivo), '') IS NULL THEN
        RAISE EXCEPTION 'La pausa requiere un motivo' USING ERRCODE = '23514';
    END IF;
    IF p_categoria IS NOT NULL AND p_estado_nuevo <> 'pausada' THEN
        RAISE EXCEPTION 'La categoría solo aplica a una detención' USING ERRCODE = '23514';
    END IF;

    UPDATE etapas_orden SET estado = p_estado_nuevo WHERE id = p_etapa_id;
    INSERT INTO historial_etapas (etapa_id, actor_id, estado_anterior, estado_nuevo, motivo, categoria)
    VALUES (p_etapa_id, p_actor_id, v_anterior, p_estado_nuevo, nullif(btrim(p_motivo), ''),
            CASE WHEN p_estado_nuevo = 'pausada' THEN coalesce(p_categoria, 'otro') END)
    RETURNING id INTO v_evento_id;
    RETURN v_evento_id;
END;
$$;

------------------------------------------------------------------------------
-- Privilegios de la aplicación: consulta las tres funciones de lectura
------------------------------------------------------------------------------
REVOKE ALL ON FUNCTION impedimento_etapa(bigint, text, bigint) FROM PUBLIC;
REVOKE ALL ON FUNCTION cambiar_estado_etapa(bigint, text, bigint, text, text) FROM PUBLIC;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kotoduo_app') THEN
        GRANT EXECUTE ON FUNCTION kotoduo.impedimento_etapa(bigint, text, bigint) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.etapa_disponible(bigint) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.bloqueo_etapa(bigint) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.acciones_etapa(bigint, bigint) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.cambiar_estado_etapa(bigint, text, bigint, text, text) TO kotoduo_app;
    END IF;
END
$$;

COMMIT;
