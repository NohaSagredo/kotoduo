-- Kotoduo · Migración 002
-- Completa el flujo venta → diseño → producción → consulta:
--   * roles de ventas y diseño;
--   * tipos de trabajo con rutas de etapas reutilizables;
--   * versiones de diseño con aprobación obligatoria antes de producir;
--   * sesiones de servidor, intentos de acceso y bitácora de auditoría;
--   * historial y auditoría de solo inserción;
--   * cambios de estado solo mediante funciones auditadas (SECURITY DEFINER).
BEGIN;

SET LOCAL search_path = kotoduo, pg_temp;

------------------------------------------------------------------------------
-- Roles
------------------------------------------------------------------------------
ALTER TABLE roles DROP CONSTRAINT roles_codigo_check;
ALTER TABLE roles ADD CONSTRAINT roles_codigo_check
    CHECK (codigo IN ('administracion', 'coordinacion', 'ventas', 'diseno', 'operacion'));
INSERT INTO roles (codigo, nombre) VALUES ('ventas', 'Ventas'), ('diseno', 'Diseño');

------------------------------------------------------------------------------
-- Límites de longitud: evitan textos desproporcionados en todas las capas.
------------------------------------------------------------------------------
ALTER TABLE usuarios
    ADD CONSTRAINT usuarios_identificador_largo CHECK (char_length(identificador) BETWEEN 3 AND 40),
    ADD CONSTRAINT usuarios_identificador_formato CHECK (identificador ~ '^[A-Za-z0-9._-]+$'),
    ADD CONSTRAINT usuarios_nombre_largo CHECK (char_length(nombre) <= 80);

ALTER TABLE areas
    ADD CONSTRAINT areas_codigo_largo CHECK (char_length(codigo) <= 20),
    ADD CONSTRAINT areas_nombre_largo CHECK (char_length(nombre) <= 60);

ALTER TABLE ordenes_trabajo
    ADD CONSTRAINT ordenes_codigo_largo CHECK (char_length(codigo) <= 30),
    ADD CONSTRAINT ordenes_descripcion_largo CHECK (char_length(descripcion) <= 500);

ALTER TABLE lineas_orden
    ADD CONSTRAINT lineas_producto_largo CHECK (char_length(producto) <= 120),
    ADD CONSTRAINT lineas_cantidad_maxima CHECK (cantidad <= 100000),
    ADD CONSTRAINT lineas_especificaciones_tamano CHECK (pg_column_size(especificaciones) <= 4000);

ALTER TABLE etapas_orden
    ADD CONSTRAINT etapas_actividad_largo CHECK (char_length(actividad) <= 120);

ALTER TABLE historial_etapas
    ADD CONSTRAINT historial_motivo_largo CHECK (motivo IS NULL OR char_length(motivo) <= 300);

------------------------------------------------------------------------------
-- Área habitual del usuario (permite "trabajo de mi área")
------------------------------------------------------------------------------
ALTER TABLE usuarios ADD COLUMN area_id bigint REFERENCES areas(id) ON DELETE RESTRICT;
CREATE INDEX usuarios_area_idx ON usuarios (area_id);

------------------------------------------------------------------------------
-- Tipos de trabajo y su ruta modelo
------------------------------------------------------------------------------
CREATE TABLE tipos_trabajo (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo text NOT NULL UNIQUE CHECK (codigo ~ '^[A-Z0-9_]{2,20}$'),
    nombre text NOT NULL UNIQUE CHECK (btrim(nombre) <> '' AND char_length(nombre) <= 60),
    requiere_diseno boolean NOT NULL DEFAULT true,
    activo boolean NOT NULL DEFAULT true
);

CREATE TABLE plantilla_etapas (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tipo_trabajo_id bigint NOT NULL REFERENCES tipos_trabajo(id) ON DELETE CASCADE,
    posicion integer NOT NULL CHECK (posicion > 0),
    actividad text NOT NULL CHECK (btrim(actividad) <> '' AND char_length(actividad) <= 120),
    area_id bigint NOT NULL REFERENCES areas(id) ON DELETE RESTRICT,
    UNIQUE (tipo_trabajo_id, posicion)
);
CREATE INDEX plantilla_etapas_area_idx ON plantilla_etapas (area_id);

------------------------------------------------------------------------------
-- Datos de la orden. "cliente" identifica a la organización; no se guardan
-- contactos (teléfono, correo, dirección) ni montos, según el alcance.
------------------------------------------------------------------------------
ALTER TABLE ordenes_trabajo
    ADD COLUMN cliente text CHECK (cliente IS NULL OR (btrim(cliente) <> '' AND char_length(cliente) <= 120)),
    ADD COLUMN tipo_trabajo_id bigint REFERENCES tipos_trabajo(id) ON DELETE RESTRICT,
    ADD COLUMN requiere_diseno boolean NOT NULL DEFAULT true;
CREATE INDEX ordenes_tipo_idx ON ordenes_trabajo (tipo_trabajo_id);
CREATE INDEX ordenes_compromiso_idx ON ordenes_trabajo (fecha_compromiso);
CREATE INDEX ordenes_creada_por_idx ON ordenes_trabajo (creada_por);

------------------------------------------------------------------------------
-- Versiones de diseño
------------------------------------------------------------------------------
CREATE TABLE disenos (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    orden_id bigint NOT NULL REFERENCES ordenes_trabajo(id) ON DELETE RESTRICT,
    version integer NOT NULL CHECK (version > 0),
    descripcion text NOT NULL CHECK (btrim(descripcion) <> '' AND char_length(descripcion) <= 500),
    referencia text CHECK (referencia IS NULL OR (btrim(referencia) <> '' AND char_length(referencia) <= 300)),
    estado text NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'aprobado', 'rechazado')),
    observaciones text CHECK (observaciones IS NULL OR (btrim(observaciones) <> '' AND char_length(observaciones) <= 500)),
    registrado_por bigint NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    registrado_en timestamptz NOT NULL DEFAULT now(),
    revisado_por bigint REFERENCES usuarios(id) ON DELETE RESTRICT,
    revisado_en timestamptz,
    UNIQUE (orden_id, version),
    -- Una revisión siempre deja autor y fecha; una versión pendiente no los tiene.
    CHECK ((estado = 'pendiente') = (revisado_por IS NULL)),
    CHECK ((revisado_por IS NULL) = (revisado_en IS NULL)),
    -- Rechazar exige explicar qué corregir.
    CHECK (estado <> 'rechazado' OR observaciones IS NOT NULL)
);
CREATE INDEX disenos_estado_idx ON disenos (estado);
CREATE INDEX disenos_registrado_por_idx ON disenos (registrado_por);
CREATE INDEX disenos_revisado_por_idx ON disenos (revisado_por);

-- Estado vigente del diseño de una orden = su última versión.
CREATE FUNCTION estado_diseno(p_orden_id bigint) RETURNS text
LANGUAGE sql STABLE
SET search_path = kotoduo, pg_temp
AS $$
    SELECT CASE
        WHEN NOT o.requiere_diseno THEN 'no_requerido'
        ELSE coalesce((
            SELECT d.estado FROM disenos d
            WHERE d.orden_id = o.id ORDER BY d.version DESC LIMIT 1
        ), 'sin_diseno')
    END
    FROM ordenes_trabajo o WHERE o.id = p_orden_id;
$$;

CREATE FUNCTION registrar_diseno(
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
    v_rol text;
    v_version integer;
    v_id bigint;
BEGIN
    SELECT r.codigo INTO v_rol FROM usuarios u JOIN roles r ON r.id = u.rol_id
    WHERE u.id = p_actor_id AND u.activo;
    IF NOT FOUND OR v_rol NOT IN ('diseno', 'ventas', 'coordinacion', 'administracion') THEN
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

CREATE FUNCTION revisar_diseno(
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
    v_rol text;
    v_d disenos%ROWTYPE;
BEGIN
    SELECT r.codigo INTO v_rol FROM usuarios u JOIN roles r ON r.id = u.rol_id
    WHERE u.id = p_actor_id AND u.activo;
    IF NOT FOUND OR v_rol NOT IN ('diseno', 'administracion') THEN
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

------------------------------------------------------------------------------
-- Transiciones de etapa: reemplaza la versión 001 agregando permisos por rol
-- y el bloqueo de producción cuando el diseño no está aprobado.
------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION cambiar_estado_etapa(
    p_etapa_id bigint,
    p_estado_nuevo text,
    p_actor_id bigint,
    p_motivo text DEFAULT NULL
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
BEGIN
    SELECT orden_id INTO v_orden_id FROM etapas_orden WHERE id = p_etapa_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Etapa inexistente' USING ERRCODE = 'P0002';
    END IF;

    -- El mismo orden de bloqueo serializa las transiciones de una orden.
    PERFORM 1 FROM ordenes_trabajo WHERE id = v_orden_id FOR UPDATE;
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

    UPDATE etapas_orden SET estado = p_estado_nuevo WHERE id = p_etapa_id;
    INSERT INTO historial_etapas (etapa_id, actor_id, estado_anterior, estado_nuevo, motivo)
    VALUES (p_etapa_id, p_actor_id, v_etapa.estado, p_estado_nuevo, nullif(btrim(p_motivo), ''))
    RETURNING id INTO v_evento_id;
    RETURN v_evento_id;
END;
$$;

-- Las etapas con avance no se editan ni se eliminan: su historial es la evidencia.
CREATE FUNCTION proteger_etapa_iniciada() RETURNS trigger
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
        NEW.orden_id IS DISTINCT FROM OLD.orden_id
    ) THEN
        RAISE EXCEPTION 'Una etapa iniciada no cambia de actividad, área ni posición' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER etapas_proteger_iniciada
    BEFORE UPDATE OR DELETE ON etapas_orden
    FOR EACH ROW EXECUTE FUNCTION proteger_etapa_iniciada();

------------------------------------------------------------------------------
-- Seguridad de acceso
------------------------------------------------------------------------------
CREATE TABLE sesiones (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Solo se guarda el SHA-256 del token: una copia de la BD no permite suplantar sesiones.
    token_hash bytea NOT NULL UNIQUE CHECK (octet_length(token_hash) = 32),
    csrf_token text NOT NULL CHECK (char_length(csrf_token) >= 32),
    usuario_id bigint NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    creada_en timestamptz NOT NULL DEFAULT now(),
    expira_en timestamptz NOT NULL,
    CHECK (expira_en > creada_en)
);
CREATE INDEX sesiones_usuario_idx ON sesiones (usuario_id);
CREATE INDEX sesiones_expira_idx ON sesiones (expira_en);

CREATE TABLE intentos_acceso (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    identificador text NOT NULL CHECK (char_length(identificador) <= 80),
    ip inet,
    exitoso boolean NOT NULL,
    ocurrido_en timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX intentos_identificador_idx ON intentos_acceso (lower(identificador), ocurrido_en DESC);
CREATE INDEX intentos_ip_idx ON intentos_acceso (ip, ocurrido_en DESC);

------------------------------------------------------------------------------
-- Auditoría general (creación de órdenes, rutas, diseños, usuarios)
------------------------------------------------------------------------------
CREATE TABLE auditoria (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_id bigint REFERENCES usuarios(id) ON DELETE RESTRICT,
    accion text NOT NULL CHECK (accion ~ '^[a-z_]{3,40}$'),
    entidad text NOT NULL CHECK (entidad ~ '^[a-z_]{3,40}$'),
    entidad_id bigint,
    detalle jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(detalle) = 'object'),
    ocurrido_en timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX auditoria_entidad_idx ON auditoria (entidad, entidad_id, ocurrido_en);
CREATE INDEX auditoria_actor_idx ON auditoria (actor_id);

-- Registros de evidencia: solo inserción.
CREATE FUNCTION impedir_modificacion() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'La tabla % es de solo inserción', TG_TABLE_NAME USING ERRCODE = '42501';
END;
$$;
CREATE TRIGGER historial_solo_insercion
    BEFORE UPDATE OR DELETE ON historial_etapas
    FOR EACH ROW EXECUTE FUNCTION impedir_modificacion();
CREATE TRIGGER auditoria_solo_insercion
    BEFORE UPDATE OR DELETE ON auditoria
    FOR EACH ROW EXECUTE FUNCTION impedir_modificacion();

CREATE INDEX historial_actor_idx ON historial_etapas (actor_id);

------------------------------------------------------------------------------
-- Vista de seguimiento: estado, área actual, siguiente actividad y diseño
------------------------------------------------------------------------------
DROP VIEW resumen_ordenes;
CREATE VIEW resumen_ordenes AS
SELECT o.id, o.codigo, o.cliente, o.descripcion, o.fecha_compromiso, o.creada_en,
    t.nombre AS tipo_trabajo,
    CASE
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
    avance.total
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
) avance;

COMMIT;
