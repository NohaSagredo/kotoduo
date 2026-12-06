-- Kotoduo · Migración 010 (versión 1.7.0)
-- Qué puede hacer cada rol, en una sola tabla (docs/adr/0001-reglas-en-postgresql.md).
--
--   · capacidades y capacidades_rol: la matriz rol × capacidad. La consultan las funciones de abajo, la
--     dependencia requiere() de la API y la sesión (para que la pantalla muestre solo lo que corresponde).
--   · tiene_capacidad(): la única pregunta «¿esta persona puede…?» que hacen las reglas.
--   · Las funciones que antes comparaban el rol contra una lista ahora preguntan por la capacidad; lo demás
--     (mensajes, bloqueos, validaciones) queda igual.
--
-- Cambiar lo que puede un rol es una migración nueva que edite capacidades_rol (y la matriz de
-- tests/test_02_autorizacion.py). No cierra sesiones: la pantalla vuelve a leer las capacidades tras un 403.
--
-- En una instalación existente se aplica una sola vez, con el propietario del esquema (desplegar.sh lo hace solo).
BEGIN;

SET LOCAL search_path = kotoduo, pg_temp;

CREATE TABLE capacidades (
    codigo text PRIMARY KEY CHECK (codigo ~ '^[a-z_]+$'),
    descripcion text NOT NULL CHECK (btrim(descripcion) <> '')
);

CREATE TABLE capacidades_rol (
    rol_id bigint NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    capacidad text NOT NULL REFERENCES capacidades(codigo) ON DELETE CASCADE,
    PRIMARY KEY (rol_id, capacidad)
);
CREATE INDEX capacidades_rol_capacidad_idx ON capacidades_rol (capacidad);

INSERT INTO capacidades (codigo, descripcion) VALUES
    ('crear_ordenes', 'Registrar órdenes y cambiar sus datos, líneas y materiales'),
    ('entregar_ordenes', 'Registrar la entrega de una orden terminada'),
    ('anular_ordenes', 'Anular una orden con un motivo'),
    ('planificar', 'Armar la ruta de etapas, asignar responsables, marcar materiales disponibles y ver la bitácora'),
    ('operar_etapas', 'Iniciar, detener y completar etapas y registrar producción'),
    ('operar_cualquier_etapa', 'Operar también etapas asignadas a otra persona'),
    ('tomar_etapas', 'Tomar una etapa libre de su área'),
    ('registrar_diseno', 'Subir versiones de diseño y ver los diseños y sus archivos originales'),
    ('revisar_diseno', 'Aprobar o rechazar una versión de diseño'),
    ('ver_indicadores', 'Ver y descargar los indicadores del taller'),
    ('administrar', 'Administrar cuentas, áreas y tipos de trabajo');

-- La misma matriz que tenían las funciones y la API hasta la versión 1.6.0.
INSERT INTO capacidades_rol (rol_id, capacidad)
SELECT r.id, v.capacidad
FROM (VALUES
    ('ventas', 'crear_ordenes'), ('ventas', 'entregar_ordenes'), ('ventas', 'registrar_diseno'),
    ('diseno', 'registrar_diseno'), ('diseno', 'revisar_diseno'),
    ('operacion', 'operar_etapas'), ('operacion', 'tomar_etapas'),
    ('coordinacion', 'crear_ordenes'), ('coordinacion', 'entregar_ordenes'), ('coordinacion', 'anular_ordenes'),
    ('coordinacion', 'planificar'), ('coordinacion', 'operar_etapas'), ('coordinacion', 'operar_cualquier_etapa'),
    ('coordinacion', 'registrar_diseno'), ('coordinacion', 'ver_indicadores'),
    ('administracion', 'crear_ordenes'), ('administracion', 'entregar_ordenes'), ('administracion', 'anular_ordenes'),
    ('administracion', 'planificar'), ('administracion', 'operar_etapas'), ('administracion', 'operar_cualquier_etapa'),
    ('administracion', 'registrar_diseno'), ('administracion', 'revisar_diseno'), ('administracion', 'ver_indicadores'),
    ('administracion', 'administrar')
) v(rol, capacidad) JOIN roles r ON r.codigo = v.rol;

-- ¿Puede la persona (activa) hacer esto? Una capacidad mal escrita es un error, no un «no» silencioso.
CREATE FUNCTION tiene_capacidad(p_usuario_id bigint, p_capacidad text) RETURNS boolean
LANGUAGE plpgsql STABLE
SET search_path = kotoduo, pg_temp
AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM capacidades WHERE codigo = p_capacidad) THEN
        RAISE EXCEPTION 'Capacidad desconocida: %', p_capacidad;
    END IF;
    RETURN EXISTS (SELECT 1 FROM usuarios u JOIN capacidades_rol c ON c.rol_id = u.rol_id
                   WHERE u.id = p_usuario_id AND u.activo AND c.capacidad = p_capacidad);
END;
$$;

-- adjuntar_archivo_diseno (antes en 008_mejoras_taller.sql)
CREATE OR REPLACE FUNCTION adjuntar_archivo_diseno(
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
    v_d disenos%ROWTYPE;
    v_id bigint;
BEGIN
    IF NOT tiene_capacidad(p_actor_id, 'registrar_diseno') THEN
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

-- agregar_material (antes en 009_permisos_materiales.sql)
CREATE OR REPLACE FUNCTION agregar_material(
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
    v_id bigint;
BEGIN
    PERFORM validar_cambio_material(p_actor_id, p_orden_id, p_etapa_id);
    IF p_disponible AND NOT tiene_capacidad(p_actor_id, 'planificar') THEN
        RAISE EXCEPTION 'Solo coordinación marca un material como disponible' USING ERRCODE = '42501';
    END IF;
    INSERT INTO materiales_orden (orden_id, etapa_id, descripcion, cantidad, disponible, actualizado_por)
    VALUES (p_orden_id, p_etapa_id, btrim(p_descripcion), nullif(btrim(p_cantidad), ''), p_disponible, p_actor_id)
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;

-- cerrar_orden (antes en 007_operacion_completa.sql)
CREATE OR REPLACE FUNCTION cerrar_orden(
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
    v_orden ordenes_trabajo%ROWTYPE;
BEGIN
    SELECT * INTO v_orden FROM ordenes_trabajo WHERE id = p_orden_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Orden inexistente' USING ERRCODE = 'P0002';
    END IF;
    IF v_orden.cierre IS NOT NULL THEN
        RAISE EXCEPTION 'La orden ya está %', v_orden.cierre USING ERRCODE = '23514';
    END IF;

    IF p_cierre = 'entregada' THEN
        IF NOT tiene_capacidad(p_actor_id, 'entregar_ordenes') THEN
            RAISE EXCEPTION 'Sin permiso para registrar la entrega' USING ERRCODE = '42501';
        END IF;
        IF NOT EXISTS (SELECT 1 FROM etapas_orden WHERE orden_id = p_orden_id)
           OR EXISTS (SELECT 1 FROM etapas_orden WHERE orden_id = p_orden_id AND estado <> 'completada') THEN
            RAISE EXCEPTION 'Solo se entrega una orden con todas sus etapas completadas' USING ERRCODE = '23514';
        END IF;
    ELSIF p_cierre = 'anulada' THEN
        IF NOT tiene_capacidad(p_actor_id, 'anular_ordenes') THEN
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

-- marcar_material (antes en 009_permisos_materiales.sql)
CREATE OR REPLACE FUNCTION marcar_material(p_material_id bigint, p_actor_id bigint, p_disponible boolean) RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
BEGIN
    IF NOT tiene_capacidad(p_actor_id, 'planificar') THEN
        RAISE EXCEPTION 'Solo coordinación marca un material como disponible' USING ERRCODE = '42501';
    END IF;
    UPDATE materiales_orden SET disponible = p_disponible, actualizado_por = p_actor_id, actualizado_en = now()
    WHERE id = p_material_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Material no encontrado' USING ERRCODE = 'P0002';
    END IF;
END;
$$;

-- registrar_diseno (antes en 002_flujo_completo.sql)
CREATE OR REPLACE FUNCTION registrar_diseno(
    p_orden_id bigint,
    p_actor_id bigint,
    p_descripcion text,
    p_referencia text DEFAULT NULL
) RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_version integer;
    v_id bigint;
BEGIN
    IF NOT tiene_capacidad(p_actor_id, 'registrar_diseno') THEN
        RAISE EXCEPTION 'Sin permiso para registrar diseños' USING ERRCODE = '42501';
    END IF;

    PERFORM 1 FROM ordenes_trabajo WHERE id = p_orden_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Orden inexistente' USING ERRCODE = 'P0002';
    END IF;
    IF EXISTS (SELECT 1 FROM etapas_orden WHERE orden_id = p_orden_id AND estado <> 'pendiente') THEN
        RAISE EXCEPTION 'La producción ya comenzó; el diseño no puede cambiar' USING ERRCODE = '23514';
    END IF;

    SELECT coalesce(max(version), 0) + 1 INTO v_version FROM disenos WHERE orden_id = p_orden_id;
    INSERT INTO disenos (orden_id, version, descripcion, referencia, registrado_por)
    VALUES (p_orden_id, v_version, btrim(p_descripcion), nullif(btrim(p_referencia), ''), p_actor_id)
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;

-- registrar_produccion (antes en 008_mejoras_taller.sql)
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

    IF NOT tiene_capacidad(p_actor_id, 'operar_etapas') THEN
        RAISE EXCEPTION 'Sin permiso para registrar producción' USING ERRCODE = '42501';
    END IF;
    IF v_etapa.responsable_id IS DISTINCT FROM p_actor_id AND NOT tiene_capacidad(p_actor_id, 'operar_cualquier_etapa') THEN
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

-- revisar_diseno (antes en 002_flujo_completo.sql)
CREATE OR REPLACE FUNCTION revisar_diseno(
    p_diseno_id bigint,
    p_decision text,
    p_actor_id bigint,
    p_observaciones text DEFAULT NULL
) RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_d disenos%ROWTYPE;
BEGIN
    IF NOT tiene_capacidad(p_actor_id, 'revisar_diseno') THEN
        RAISE EXCEPTION 'Solo diseño puede aprobar o rechazar' USING ERRCODE = '42501';
    END IF;

    SELECT * INTO v_d FROM disenos WHERE id = p_diseno_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Diseño inexistente' USING ERRCODE = 'P0002';
    END IF;
    PERFORM 1 FROM ordenes_trabajo WHERE id = v_d.orden_id FOR UPDATE;
    SELECT * INTO v_d FROM disenos WHERE id = p_diseno_id FOR UPDATE;

    IF v_d.estado <> 'pendiente' THEN
        RAISE EXCEPTION 'El diseño ya fue revisado' USING ERRCODE = '23514';
    END IF;
    IF EXISTS (SELECT 1 FROM disenos WHERE orden_id = v_d.orden_id AND version > v_d.version) THEN
        RAISE EXCEPTION 'Existe una versión más reciente' USING ERRCODE = '23514';
    END IF;
    IF p_decision NOT IN ('aprobado', 'rechazado') OR p_decision IS NULL THEN
        RAISE EXCEPTION 'Decisión no válida' USING ERRCODE = '23514';
    END IF;
    IF p_decision = 'rechazado' AND nullif(btrim(p_observaciones), '') IS NULL THEN
        RAISE EXCEPTION 'El rechazo requiere observaciones' USING ERRCODE = '23514';
    END IF;

    UPDATE disenos
    SET estado = p_decision,
        observaciones = nullif(btrim(p_observaciones), ''),
        revisado_por = p_actor_id,
        revisado_en = now()
    WHERE id = p_diseno_id;
END;
$$;

-- validar_cambio_material (antes en 009_permisos_materiales.sql)
CREATE OR REPLACE FUNCTION validar_cambio_material(p_actor_id bigint, p_orden_id bigint, p_etapa_id bigint) RETURNS text
LANGUAGE plpgsql
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_rol text := rol_activo(p_actor_id);
BEGIN
    IF NOT tiene_capacidad(p_actor_id, 'crear_ordenes') THEN
        RAISE EXCEPTION 'Tu perfil no puede cambiar los materiales' USING ERRCODE = '42501';
    END IF;
    PERFORM 1 FROM ordenes_trabajo WHERE id = p_orden_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Orden inexistente' USING ERRCODE = 'P0002';
    END IF;
    IF NOT tiene_capacidad(p_actor_id, 'planificar')
       AND EXISTS (SELECT 1 FROM etapas_orden WHERE orden_id = p_orden_id AND estado <> 'pendiente') THEN
        RAISE EXCEPTION 'La producción ya comenzó: los materiales los ajusta coordinación' USING ERRCODE = '42501';
    END IF;
    IF etapa_material_iniciada(p_orden_id, p_etapa_id) THEN
        RAISE EXCEPTION 'Esa etapa ya comenzó: sus materiales no se modifican' USING ERRCODE = '23514';
    END IF;
    RETURN v_rol;
END;
$$;

------------------------------------------------------------------------------
-- Privilegios de la aplicación: lee la matriz, no la cambia
------------------------------------------------------------------------------
REVOKE ALL ON FUNCTION tiene_capacidad(bigint, text) FROM PUBLIC;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kotoduo_app') THEN
        GRANT SELECT ON kotoduo.capacidades, kotoduo.capacidades_rol TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.tiene_capacidad(bigint, text) TO kotoduo_app;
    END IF;
END
$$;

COMMIT;
