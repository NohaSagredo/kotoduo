BEGIN;

CREATE SCHEMA kotoduo;
REVOKE ALL ON SCHEMA kotoduo FROM PUBLIC;

CREATE TABLE kotoduo.roles (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo text NOT NULL UNIQUE CHECK (codigo IN ('administracion', 'coordinacion', 'operacion')),
    nombre text NOT NULL CHECK (btrim(nombre) <> '')
);

INSERT INTO kotoduo.roles (codigo, nombre) VALUES
    ('administracion', 'Administración'),
    ('coordinacion', 'Coordinación de producción'),
    ('operacion', 'Operación');

CREATE TABLE kotoduo.usuarios (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    identificador text NOT NULL CHECK (btrim(identificador) <> ''),
    nombre text NOT NULL CHECK (btrim(nombre) <> ''),
    password_hash text NOT NULL CHECK (btrim(password_hash) <> ''),
    rol_id bigint NOT NULL REFERENCES kotoduo.roles(id) ON DELETE RESTRICT,
    activo boolean NOT NULL DEFAULT true,
    creado_en timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX usuarios_identificador_uq ON kotoduo.usuarios (lower(btrim(identificador)));

CREATE TABLE kotoduo.areas (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo text NOT NULL UNIQUE CHECK (btrim(codigo) <> ''),
    nombre text NOT NULL UNIQUE CHECK (btrim(nombre) <> ''),
    activa boolean NOT NULL DEFAULT true
);

CREATE TABLE kotoduo.ordenes_trabajo (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo text NOT NULL CHECK (btrim(codigo) <> ''),
    descripcion text NOT NULL CHECK (btrim(descripcion) <> ''),
    fecha_compromiso date,
    creada_por bigint NOT NULL REFERENCES kotoduo.usuarios(id) ON DELETE RESTRICT,
    creada_en timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ordenes_codigo_uq ON kotoduo.ordenes_trabajo (upper(btrim(codigo)));

CREATE TABLE kotoduo.lineas_orden (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    orden_id bigint NOT NULL REFERENCES kotoduo.ordenes_trabajo(id) ON DELETE RESTRICT,
    producto text NOT NULL CHECK (btrim(producto) <> ''),
    cantidad integer NOT NULL CHECK (cantidad > 0),
    especificaciones jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(especificaciones) = 'object')
);
CREATE INDEX lineas_orden_orden_idx ON kotoduo.lineas_orden (orden_id);

CREATE TABLE kotoduo.etapas_orden (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    orden_id bigint NOT NULL REFERENCES kotoduo.ordenes_trabajo(id) ON DELETE RESTRICT,
    posicion integer NOT NULL CHECK (posicion > 0),
    actividad text NOT NULL CHECK (btrim(actividad) <> ''),
    area_id bigint NOT NULL REFERENCES kotoduo.areas(id) ON DELETE RESTRICT,
    responsable_id bigint REFERENCES kotoduo.usuarios(id) ON DELETE RESTRICT,
    estado text NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'en_proceso', 'pausada', 'completada')),
    UNIQUE (orden_id, posicion)
);
CREATE INDEX etapas_area_estado_idx ON kotoduo.etapas_orden (area_id, estado);
CREATE INDEX etapas_responsable_idx ON kotoduo.etapas_orden (responsable_id);

CREATE TABLE kotoduo.historial_etapas (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    etapa_id bigint NOT NULL REFERENCES kotoduo.etapas_orden(id) ON DELETE RESTRICT,
    actor_id bigint NOT NULL REFERENCES kotoduo.usuarios(id) ON DELETE RESTRICT,
    estado_anterior text NOT NULL CHECK (estado_anterior IN ('pendiente', 'en_proceso', 'pausada', 'completada')),
    estado_nuevo text NOT NULL CHECK (estado_nuevo IN ('pendiente', 'en_proceso', 'pausada', 'completada')),
    motivo text CHECK (motivo IS NULL OR btrim(motivo) <> ''),
    ocurrido_en timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (estado_anterior <> estado_nuevo),
    CHECK (estado_nuevo <> 'pausada' OR motivo IS NOT NULL)
);
CREATE INDEX historial_etapa_fecha_idx ON kotoduo.historial_etapas (etapa_id, ocurrido_en);

CREATE FUNCTION kotoduo.cambiar_estado_etapa(
    p_etapa_id bigint,
    p_estado_nuevo text,
    p_actor_id bigint,
    p_motivo text DEFAULT NULL
) RETURNS bigint
LANGUAGE plpgsql
AS $$
DECLARE
    v_orden_id bigint;
    v_etapa kotoduo.etapas_orden%ROWTYPE;
    v_rol text;
    v_evento_id bigint;
BEGIN
    SELECT orden_id INTO v_orden_id FROM kotoduo.etapas_orden WHERE id = p_etapa_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Etapa inexistente' USING ERRCODE = 'P0002';
    END IF;

    -- El mismo orden de bloqueo serializa las transiciones de una orden.
    PERFORM 1 FROM kotoduo.ordenes_trabajo WHERE id = v_orden_id FOR UPDATE;
    SELECT * INTO v_etapa FROM kotoduo.etapas_orden WHERE id = p_etapa_id FOR UPDATE;

    SELECT r.codigo INTO v_rol
    FROM kotoduo.usuarios u JOIN kotoduo.roles r ON r.id = u.rol_id
    WHERE u.id = p_actor_id AND u.activo;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Usuario inexistente o inactivo' USING ERRCODE = '42501';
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
        SELECT 1 FROM kotoduo.etapas_orden
        WHERE orden_id = v_orden_id AND posicion < v_etapa.posicion AND estado <> 'completada'
    ) THEN
        RAISE EXCEPTION 'Existen etapas anteriores sin completar' USING ERRCODE = '23514';
    END IF;

    UPDATE kotoduo.etapas_orden SET estado = p_estado_nuevo WHERE id = p_etapa_id;
    INSERT INTO kotoduo.historial_etapas (etapa_id, actor_id, estado_anterior, estado_nuevo, motivo)
    VALUES (p_etapa_id, p_actor_id, v_etapa.estado, p_estado_nuevo, nullif(btrim(p_motivo), ''))
    RETURNING id INTO v_evento_id;
    RETURN v_evento_id;
END;
$$;
REVOKE ALL ON FUNCTION kotoduo.cambiar_estado_etapa(bigint, text, bigint, text) FROM PUBLIC;

CREATE VIEW kotoduo.resumen_ordenes AS
SELECT o.id, o.codigo, o.descripcion, o.fecha_compromiso,
    CASE
        WHEN NOT EXISTS (SELECT 1 FROM kotoduo.etapas_orden e WHERE e.orden_id = o.id) THEN 'sin_planificar'
        WHEN siguiente.id IS NULL THEN 'completada'
        ELSE siguiente.estado
    END AS estado,
    siguiente.id AS etapa_actual_id,
    siguiente.actividad AS actividad_actual,
    a.nombre AS area_actual,
    proxima.actividad AS siguiente_actividad
FROM kotoduo.ordenes_trabajo o
LEFT JOIN LATERAL (
    SELECT e.id, e.posicion, e.actividad, e.area_id, e.estado
    FROM kotoduo.etapas_orden e
    WHERE e.orden_id = o.id AND e.estado <> 'completada'
    ORDER BY e.posicion LIMIT 1
) siguiente ON true
LEFT JOIN kotoduo.areas a ON a.id = siguiente.area_id
LEFT JOIN LATERAL (
    SELECT e.actividad FROM kotoduo.etapas_orden e
    WHERE e.orden_id = o.id AND e.posicion > siguiente.posicion
    ORDER BY e.posicion LIMIT 1
) proxima ON true;

COMMIT;
