-- Kotoduo · Migración 012 (versión 1.8.0)
-- Incidencias que se resuelven con un comentario y avisos por WhatsApp (docs/adr/0002-avisos-whatsapp.md).
--
--   · incidencias: cada detención («Reportar problema») abre una incidencia. Coordinación la marca resuelta con un
--     comentario (desde la app o desde WhatsApp); reanudar la etapa también la cierra. La descripción del
--     operario sigue en historial_etapas (que es de solo inserción): la incidencia la referencia.
--   · eventos_notificacion: qué se avisa por WhatsApp, con qué plantilla y a qué capacidad.
--   · notificaciones: la bandeja de salida. Los eventos se encolan en la misma transacción que los produce
--     (si WhatsApp falla, el aviso no se pierde: el despachador lo reintenta).
--   · usuarios.telefono / whatsapp_desde: cada persona da (y retira) su consentimiento; sin él no recibe nada.
--   · pedir_comentario() y comentar_por_whatsapp(): el botón «Marcar resuelta» pide el comentario y la respuesta
--     de la persona resuelve la incidencia. Todos los textos que ve la persona salen de aquí.
--
-- En una instalación existente se aplica una sola vez, con el propietario del esquema (desplegar.sh lo hace solo).
BEGIN;

SET LOCAL search_path = kotoduo, pg_temp;

------------------------------------------------------------------------------
-- Teléfono y consentimiento
------------------------------------------------------------------------------
ALTER TABLE usuarios
    ADD COLUMN telefono text CHECK (telefono ~ '^[1-9][0-9]{7,14}$'),
    ADD COLUMN whatsapp_desde timestamptz,
    ADD CONSTRAINT usuarios_whatsapp_con_telefono CHECK (whatsapp_desde IS NULL OR telefono IS NOT NULL);
CREATE UNIQUE INDEX usuarios_telefono_idx ON usuarios (telefono) WHERE telefono IS NOT NULL;

------------------------------------------------------------------------------
-- Capacidad nueva: resolver incidencias
------------------------------------------------------------------------------
INSERT INTO capacidades (codigo, descripcion) VALUES
    ('resolver_incidencias', 'Marcar resuelta una incidencia, con un comentario de cómo se resolvió');
INSERT INTO capacidades_rol (rol_id, capacidad)
SELECT r.id, 'resolver_incidencias' FROM roles r WHERE r.codigo IN ('coordinacion', 'administracion');

------------------------------------------------------------------------------
-- Incidencias
------------------------------------------------------------------------------
CREATE TABLE incidencias (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    evento_id bigint NOT NULL UNIQUE REFERENCES historial_etapas(id) ON DELETE RESTRICT,
    etapa_id bigint NOT NULL REFERENCES etapas_orden(id) ON DELETE RESTRICT,
    abierta_en timestamptz NOT NULL,
    resuelta_en timestamptz,
    resuelta_por bigint REFERENCES usuarios(id) ON DELETE RESTRICT,
    via text CHECK (via IN ('web', 'whatsapp', 'reanudacion')),
    comentario text CHECK (comentario IS NULL OR char_length(btrim(comentario)) BETWEEN 3 AND 500),
    -- Cerrada = quién, cuándo y por qué vía, todo junto.
    CHECK ((resuelta_en IS NULL) = (resuelta_por IS NULL) AND (resuelta_en IS NULL) = (via IS NULL)),
    -- Quien la resuelve explica cómo; solo reanudar la etapa la cierra sin comentario.
    CHECK (via IS NULL OR via = 'reanudacion' OR comentario IS NOT NULL),
    CHECK (via IS NOT NULL OR comentario IS NULL)
);
CREATE INDEX incidencias_etapa_idx ON incidencias (etapa_id, abierta_en);
CREATE INDEX incidencias_resuelta_por_idx ON incidencias (resuelta_por);

-- Las detenciones anteriores a esta versión: abiertas si la etapa sigue detenida, cerradas al reanudar si no.
INSERT INTO incidencias (evento_id, etapa_id, abierta_en, resuelta_en, resuelta_por, via)
SELECT h.id, h.etapa_id, h.ocurrido_en, s.ocurrido_en, s.actor_id, CASE WHEN s.id IS NOT NULL THEN 'reanudacion' END
FROM historial_etapas h
LEFT JOIN LATERAL (SELECT x.id, x.ocurrido_en, x.actor_id FROM historial_etapas x
                   WHERE x.etapa_id = h.etapa_id AND x.id > h.id AND x.estado_anterior = 'pausada'
                   ORDER BY x.id LIMIT 1) s ON true
WHERE h.estado_nuevo = 'pausada';

------------------------------------------------------------------------------
-- Qué se avisa y la bandeja de salida
------------------------------------------------------------------------------
CREATE TABLE eventos_notificacion (
    codigo text PRIMARY KEY CHECK (codigo ~ '^[a-z_]+$'),
    plantilla text NOT NULL UNIQUE CHECK (plantilla ~ '^[a-z0-9_]+$'),
    capacidad text NOT NULL REFERENCES capacidades(codigo) ON DELETE RESTRICT,
    con_boton boolean NOT NULL DEFAULT false,
    descripcion text NOT NULL CHECK (btrim(descripcion) <> '')
);
CREATE INDEX eventos_notificacion_capacidad_idx ON eventos_notificacion (capacidad);
INSERT INTO eventos_notificacion (codigo, plantilla, capacidad, con_boton, descripcion) VALUES
    ('incidencia', 'kotoduo_incidencia', 'resolver_incidencias', true, 'Un operario reportó un problema y la etapa quedó detenida'),
    ('diseno_por_revisar', 'kotoduo_diseno_por_revisar', 'revisar_diseno', false, 'Hay una versión de diseño esperando revisión'),
    ('orden_atrasada', 'kotoduo_orden_atrasada', 'planificar', false, 'Una orden pasó su fecha de compromiso sin terminar'),
    ('orden_lista', 'kotoduo_orden_lista', 'entregar_ordenes', false, 'Una orden completó todas sus etapas y está lista para entregar');

CREATE TABLE notificaciones (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    evento text NOT NULL REFERENCES eventos_notificacion(codigo) ON DELETE RESTRICT,
    referencia_id bigint NOT NULL,
    usuario_id bigint NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    telefono text NOT NULL,
    parametros jsonb NOT NULL CHECK (jsonb_typeof(parametros) = 'array'),
    token text UNIQUE,
    estado text NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'enviada', 'entregada', 'leida', 'fallida', 'cancelada')),
    intentos integer NOT NULL DEFAULT 0 CHECK (intentos >= 0),
    proximo_intento timestamptz NOT NULL DEFAULT clock_timestamp(),
    mensaje_id text UNIQUE,
    error text,
    creada_en timestamptz NOT NULL DEFAULT clock_timestamp(),
    actualizada_en timestamptz NOT NULL DEFAULT clock_timestamp(),
    -- Cada evento se avisa una sola vez a cada persona.
    UNIQUE (evento, referencia_id, usuario_id)
);
CREATE INDEX notificaciones_pendientes_idx ON notificaciones (proximo_intento) WHERE estado = 'pendiente';
CREATE INDEX notificaciones_usuario_idx ON notificaciones (usuario_id, creada_en);

-- A quién le pidió WhatsApp el comentario, y de qué incidencia (vence a los 30 minutos).
CREATE TABLE whatsapp_pendientes (
    telefono text PRIMARY KEY,
    notificacion_id bigint NOT NULL REFERENCES notificaciones(id) ON DELETE CASCADE,
    desde timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX whatsapp_pendientes_notificacion_idx ON whatsapp_pendientes (notificacion_id);

-- Mensajes de WhatsApp ya procesados: Meta reenvía un webhook si no recibió respuesta a tiempo.
CREATE TABLE whatsapp_recibidos (
    mensaje_id text PRIMARY KEY CHECK (char_length(mensaje_id) <= 200),
    recibido_en timestamptz NOT NULL DEFAULT clock_timestamp()
);

------------------------------------------------------------------------------
-- Textos de los avisos
------------------------------------------------------------------------------
-- Meta rechaza parámetros con saltos de línea, tabulaciones o más de 4 espacios seguidos.
CREATE FUNCTION texto_aviso(p_texto text, p_maximo integer DEFAULT 200) RETURNS text
LANGUAGE sql IMMUTABLE
SET search_path = kotoduo, pg_temp
AS $$
    SELECT CASE WHEN char_length(t) > p_maximo THEN left(t, p_maximo - 1) || '…' ELSE t END
    FROM (SELECT coalesce(nullif(regexp_replace(btrim(coalesce(p_texto, '')), '\s+', ' ', 'g'), ''), '—') AS t) x;
$$;

CREATE FUNCTION hora_taller(p_momento timestamptz) RETURNS text
LANGUAGE sql STABLE
SET search_path = kotoduo, pg_temp
AS $$ SELECT to_char(p_momento AT TIME ZONE 'America/Santiago', 'HH24:MI') $$;

CREATE FUNCTION productos_orden(p_orden_id bigint) RETURNS text
LANGUAGE sql STABLE
SET search_path = kotoduo, pg_temp
AS $$
    SELECT texto_aviso(string_agg(l.producto || ' ×' || l.cantidad, ', ' ORDER BY l.id), 120)
    FROM lineas_orden l WHERE l.orden_id = p_orden_id;
$$;

CREATE FUNCTION categoria_detencion(p_categoria text) RETURNS text
LANGUAGE sql IMMUTABLE
SET search_path = kotoduo, pg_temp
AS $$
    SELECT CASE p_categoria WHEN 'insumos' THEN 'Falta de insumos' WHEN 'maquina' THEN 'Falla de máquina'
        WHEN 'diseno' THEN 'Duda o error de diseño' WHEN 'personal' THEN 'Falta de personal'
        WHEN 'calidad' THEN 'Problema de calidad' ELSE 'Otro' END;
$$;

------------------------------------------------------------------------------
-- Encolar: una fila por persona activa con la capacidad del evento, teléfono y consentimiento
------------------------------------------------------------------------------
CREATE FUNCTION encolar_notificacion(p_evento text, p_referencia_id bigint, p_parametros jsonb) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_evento eventos_notificacion%ROWTYPE;
    v_filas integer;
BEGIN
    SELECT * INTO v_evento FROM eventos_notificacion WHERE codigo = p_evento;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Evento de aviso desconocido: %', p_evento;
    END IF;
    INSERT INTO notificaciones (evento, referencia_id, usuario_id, telefono, parametros, token)
    SELECT p_evento, p_referencia_id, u.id, u.telefono, p_parametros,
           CASE WHEN v_evento.con_boton THEN replace(gen_random_uuid()::text, '-', '') END
    FROM usuarios u
    WHERE u.activo AND u.telefono IS NOT NULL AND u.whatsapp_desde IS NOT NULL
      AND tiene_capacidad(u.id, v_evento.capacidad)
    ON CONFLICT (evento, referencia_id, usuario_id) DO NOTHING;
    GET DIAGNOSTICS v_filas = ROW_COUNT;
    RETURN v_filas;
END;
$$;

-- Cada cambio de estado de una etapa: abre la incidencia al detenerla, la cierra al reanudar y avisa
-- cuando la orden queda completa.
CREATE FUNCTION al_registrar_evento_etapa() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_incidencia bigint;
    v_orden ordenes_trabajo%ROWTYPE;
BEGIN
    SELECT o.* INTO v_orden FROM ordenes_trabajo o JOIN etapas_orden e ON e.orden_id = o.id WHERE e.id = NEW.etapa_id;

    IF NEW.estado_nuevo = 'pausada' THEN
        INSERT INTO incidencias (evento_id, etapa_id, abierta_en) VALUES (NEW.id, NEW.etapa_id, NEW.ocurrido_en)
        RETURNING id INTO v_incidencia;
        PERFORM encolar_notificacion('incidencia', v_incidencia, jsonb_build_array(
            v_orden.codigo,
            coalesce(productos_orden(v_orden.id), '—'),
            (SELECT texto_aviso(e.actividad || ' · ' || a.nombre, 120) FROM etapas_orden e JOIN areas a ON a.id = e.area_id
             WHERE e.id = NEW.etapa_id),
            (SELECT texto_aviso(u.nombre, 120) FROM usuarios u WHERE u.id = NEW.actor_id),
            hora_taller(NEW.ocurrido_en),
            texto_aviso(categoria_detencion(NEW.categoria) || ': ' || NEW.motivo, 300)));
    ELSIF NEW.estado_anterior = 'pausada' AND NEW.estado_nuevo = 'en_proceso' THEN
        -- Si nadie la marcó resuelta, reanudar la etapa la cierra (sin comentario: no es una resolución).
        DELETE FROM whatsapp_pendientes w USING notificaciones n, incidencias i
        WHERE w.notificacion_id = n.id AND n.evento = 'incidencia' AND n.referencia_id = i.id
          AND i.etapa_id = NEW.etapa_id AND i.resuelta_en IS NULL;
        UPDATE incidencias SET resuelta_en = NEW.ocurrido_en, resuelta_por = NEW.actor_id, via = 'reanudacion'
        WHERE etapa_id = NEW.etapa_id AND resuelta_en IS NULL;
    ELSIF NEW.estado_nuevo = 'completada'
          AND NOT EXISTS (SELECT 1 FROM etapas_orden e WHERE e.orden_id = v_orden.id AND e.estado <> 'completada') THEN
        PERFORM encolar_notificacion('orden_lista', v_orden.id, jsonb_build_array(
            v_orden.codigo, texto_aviso(coalesce(v_orden.cliente, 'cliente sin nombre'), 120)));
    END IF;
    RETURN NULL;
END;
$$;
CREATE TRIGGER historial_avisos AFTER INSERT ON historial_etapas
    FOR EACH ROW EXECUTE FUNCTION al_registrar_evento_etapa();

CREATE FUNCTION al_registrar_diseno() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
BEGIN
    PERFORM encolar_notificacion('diseno_por_revisar', NEW.id, jsonb_build_array(
        (SELECT o.codigo FROM ordenes_trabajo o WHERE o.id = NEW.orden_id),
        NEW.version::text,
        (SELECT texto_aviso(u.nombre, 120) FROM usuarios u WHERE u.id = NEW.registrado_por),
        hora_taller(NEW.registrado_en)));
    RETURN NULL;
END;
$$;
CREATE TRIGGER disenos_avisos AFTER INSERT ON disenos
    FOR EACH ROW WHEN (NEW.estado = 'pendiente') EXECUTE FUNCTION al_registrar_diseno();

-- Órdenes abiertas que pasaron su fecha de compromiso en los últimos 3 días (una vez por orden y persona;
-- quien recién da su consentimiento no recibe el atraso de órdenes antiguas). Lo llama el despachador.
CREATE FUNCTION encolar_atrasadas() RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_total integer := 0;
    v_orden record;
    v_hoy date := (now() AT TIME ZONE 'America/Santiago')::date;
BEGIN
    FOR v_orden IN
        SELECT o.id, o.codigo, o.cliente, o.fecha_compromiso,
               (SELECT count(*) FROM etapas_orden e WHERE e.orden_id = o.id AND e.estado <> 'completada') AS faltan
        FROM ordenes_trabajo o
        WHERE o.cierre IS NULL AND o.fecha_compromiso < v_hoy AND o.fecha_compromiso >= v_hoy - 3
    LOOP
        CONTINUE WHEN v_orden.faltan = 0;
        v_total := v_total + encolar_notificacion('orden_atrasada', v_orden.id, jsonb_build_array(
            v_orden.codigo, texto_aviso(coalesce(v_orden.cliente, 'cliente sin nombre'), 120),
            to_char(v_orden.fecha_compromiso, 'DD-MM-YYYY'), v_orden.faltan::text));
    END LOOP;
    RETURN v_total;
END;
$$;

------------------------------------------------------------------------------
-- Resolver una incidencia (desde la app o desde WhatsApp)
------------------------------------------------------------------------------
CREATE FUNCTION resolver_incidencia(p_incidencia_id bigint, p_actor_id bigint, p_via text, p_comentario text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_inc incidencias%ROWTYPE;
    v_comentario text := btrim(p_comentario);
    v_orden text;
BEGIN
    SELECT * INTO v_inc FROM incidencias WHERE id = p_incidencia_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Incidencia inexistente' USING ERRCODE = 'P0002';
    END IF;
    IF NOT tiene_capacidad(p_actor_id, 'resolver_incidencias') THEN
        RAISE EXCEPTION 'Tu perfil no resuelve incidencias' USING ERRCODE = '42501';
    END IF;
    IF p_via NOT IN ('web', 'whatsapp') THEN
        RAISE EXCEPTION 'Vía de resolución no válida' USING ERRCODE = '23514';
    END IF;
    IF v_inc.resuelta_en IS NOT NULL THEN
        RETURN jsonb_build_object('ya_estaba', true, 'resuelta_en', v_inc.resuelta_en, 'via', v_inc.via,
            'comentario', v_inc.comentario, 'resuelta_por', (SELECT nombre FROM usuarios WHERE id = v_inc.resuelta_por));
    END IF;
    IF v_comentario IS NULL OR char_length(v_comentario) < 3 THEN
        RAISE EXCEPTION 'Escribe cómo se resolvió (al menos 3 caracteres)' USING ERRCODE = '23514';
    END IF;
    IF char_length(v_comentario) > 500 THEN
        RAISE EXCEPTION 'El comentario puede tener hasta 500 caracteres' USING ERRCODE = '23514';
    END IF;

    UPDATE incidencias SET resuelta_en = clock_timestamp(), resuelta_por = p_actor_id, via = p_via, comentario = v_comentario
    WHERE id = p_incidencia_id RETURNING * INTO v_inc;
    DELETE FROM whatsapp_pendientes w USING notificaciones n
    WHERE w.notificacion_id = n.id AND n.evento = 'incidencia' AND n.referencia_id = p_incidencia_id;
    SELECT o.codigo INTO v_orden FROM etapas_orden e JOIN ordenes_trabajo o ON o.id = e.orden_id WHERE e.id = v_inc.etapa_id;
    INSERT INTO auditoria (actor_id, accion, entidad, entidad_id, detalle)
    VALUES (p_actor_id, 'resolver_incidencia', 'incidencia', p_incidencia_id,
            jsonb_build_object('via', p_via, 'orden', v_orden, 'comentario', v_comentario));
    RETURN jsonb_build_object('ya_estaba', false, 'resuelta_en', v_inc.resuelta_en, 'via', p_via, 'comentario', v_comentario,
        'resuelta_por', (SELECT nombre FROM usuarios WHERE id = p_actor_id), 'orden', v_orden);
END;
$$;

-- Texto de una incidencia ya resuelta, para quien vuelve a presionar el botón.
CREATE FUNCTION texto_ya_resuelta(p_incidencia_id bigint) RETURNS text
LANGUAGE sql STABLE
SET search_path = kotoduo, pg_temp
AS $$
    SELECT CASE WHEN i.via = 'reanudacion'
                THEN format('La incidencia de %s ya se cerró: %s reanudó la etapa a las %s.', o.codigo, u.nombre, hora_taller(i.resuelta_en))
                ELSE format('La incidencia de %s ya la resolvió %s a las %s: «%s».', o.codigo, u.nombre, hora_taller(i.resuelta_en), i.comentario)
           END
    FROM incidencias i JOIN etapas_orden e ON e.id = i.etapa_id JOIN ordenes_trabajo o ON o.id = e.orden_id
    JOIN usuarios u ON u.id = i.resuelta_por
    WHERE i.id = p_incidencia_id;
$$;

-- Paso 1: la persona presionó «Marcar resuelta». Devuelve lo que WhatsApp le responde.
CREATE FUNCTION pedir_comentario(p_token text, p_telefono text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_not notificaciones%ROWTYPE;
    v_inc incidencias%ROWTYPE;
    v_orden text;
BEGIN
    SELECT * INTO v_not FROM notificaciones WHERE token = p_token AND evento = 'incidencia';
    IF NOT FOUND THEN
        RETURN 'Este botón ya no es válido. Revisa las incidencias en Kotoduo.';
    END IF;
    IF v_not.telefono <> p_telefono
       OR NOT EXISTS (SELECT 1 FROM usuarios u WHERE u.id = v_not.usuario_id AND u.telefono = p_telefono AND u.whatsapp_desde IS NOT NULL) THEN
        RETURN 'Este aviso no fue enviado a este número.';
    END IF;
    IF NOT tiene_capacidad(v_not.usuario_id, 'resolver_incidencias') THEN
        RETURN 'Tu perfil ya no resuelve incidencias.';
    END IF;
    SELECT * INTO v_inc FROM incidencias WHERE id = v_not.referencia_id;
    IF v_inc.resuelta_en IS NOT NULL THEN
        RETURN texto_ya_resuelta(v_inc.id);
    END IF;
    INSERT INTO whatsapp_pendientes (telefono, notificacion_id) VALUES (p_telefono, v_not.id)
    ON CONFLICT (telefono) DO UPDATE SET notificacion_id = EXCLUDED.notificacion_id, desde = clock_timestamp();
    SELECT o.codigo INTO v_orden FROM etapas_orden e JOIN ordenes_trabajo o ON o.id = e.orden_id WHERE e.id = v_inc.etapa_id;
    RETURN format('Escribe en un mensaje cómo se resolvió la incidencia de %s. Si fue un error, responde «cancelar».', v_orden);
END;
$$;

-- Paso 2: el mensaje siguiente de esa persona es el comentario. Devuelve lo que WhatsApp le responde.
CREATE FUNCTION comentar_por_whatsapp(p_telefono text, p_texto text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_pend whatsapp_pendientes%ROWTYPE;
    v_not notificaciones%ROWTYPE;
    v_texto text := btrim(regexp_replace(coalesce(p_texto, ''), '\s+', ' ', 'g'));
    v_res jsonb;
BEGIN
    DELETE FROM whatsapp_pendientes WHERE desde < clock_timestamp() - interval '30 minutes';
    SELECT * INTO v_pend FROM whatsapp_pendientes WHERE telefono = p_telefono FOR UPDATE;
    IF NOT FOUND THEN
        RETURN 'No hay ninguna incidencia esperando tu comentario. Para resolver una, presiona «Marcar resuelta» en su aviso.';
    END IF;
    SELECT * INTO v_not FROM notificaciones WHERE id = v_pend.notificacion_id;
    IF lower(v_texto) IN ('cancelar', 'cancela', 'no') THEN
        DELETE FROM whatsapp_pendientes WHERE telefono = p_telefono;
        RETURN 'Listo, la incidencia sigue abierta.';
    END IF;
    IF char_length(v_texto) < 3 THEN
        RETURN 'Escribe un comentario un poco más largo: cómo se resolvió la incidencia.';
    END IF;
    IF char_length(v_texto) > 500 THEN
        RETURN 'El comentario puede tener hasta 500 caracteres. Escríbelo más corto.';
    END IF;
    v_res := resolver_incidencia(v_not.referencia_id, v_not.usuario_id, 'whatsapp', v_texto);
    DELETE FROM whatsapp_pendientes WHERE telefono = p_telefono;
    IF (v_res->>'ya_estaba')::boolean THEN
        RETURN texto_ya_resuelta(v_not.referencia_id);
    END IF;
    RETURN format('Listo: la incidencia de %s quedó resuelta. Comentario: «%s». El operario lo verá en Kotoduo.',
                  v_res->>'orden', v_texto);
END;
$$;

------------------------------------------------------------------------------
-- El despachador (app/despachador.py): toma, envía y anota
------------------------------------------------------------------------------
CREATE FUNCTION tomar_pendientes(p_limite integer) RETURNS SETOF notificaciones
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
BEGIN
    -- Quien retiró su consentimiento (o cambió de número) ya no recibe lo que quedó en la bandeja.
    UPDATE notificaciones n SET estado = 'cancelada', error = 'Sin consentimiento vigente', actualizada_en = clock_timestamp()
    WHERE n.estado = 'pendiente' AND NOT EXISTS (
        SELECT 1 FROM usuarios u WHERE u.id = n.usuario_id AND u.activo AND u.whatsapp_desde IS NOT NULL AND u.telefono = n.telefono);
    RETURN QUERY
        SELECT * FROM notificaciones
        WHERE estado = 'pendiente' AND proximo_intento <= clock_timestamp()
        ORDER BY proximo_intento, id
        LIMIT p_limite
        FOR UPDATE SKIP LOCKED;
END;
$$;

-- Envío exitoso (p_error nulo) o fallido: reintenta a 1, 5, 15 y 60 minutos; al 5.º fallo queda «fallida».
CREATE FUNCTION registrar_envio(p_id bigint, p_mensaje_id text, p_error text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
BEGIN
    IF p_error IS NULL THEN
        UPDATE notificaciones SET estado = 'enviada', mensaje_id = p_mensaje_id, intentos = intentos + 1, error = NULL,
               actualizada_en = clock_timestamp()
        WHERE id = p_id;
    ELSE
        UPDATE notificaciones SET intentos = intentos + 1, error = left(p_error, 500), actualizada_en = clock_timestamp(),
               estado = CASE WHEN intentos + 1 >= 5 THEN 'fallida' ELSE 'pendiente' END,
               proximo_intento = clock_timestamp() + (ARRAY[1, 5, 15, 60, 60])[least(intentos + 1, 5)] * interval '1 minute'
        WHERE id = p_id;
    END IF;
END;
$$;

-- Estados que informa Meta (sent, delivered, read, failed): solo avanzan.
CREATE FUNCTION actualizar_estado_mensaje(p_mensaje_id text, p_estado text, p_error text DEFAULT NULL) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_nuevo text := CASE p_estado WHEN 'sent' THEN 'enviada' WHEN 'delivered' THEN 'entregada'
                                  WHEN 'read' THEN 'leida' WHEN 'failed' THEN 'fallida' END;
    v_orden text[] := ARRAY['pendiente', 'enviada', 'entregada', 'leida'];
BEGIN
    IF v_nuevo IS NULL THEN
        RETURN;
    END IF;
    UPDATE notificaciones SET estado = v_nuevo, actualizada_en = clock_timestamp(),
           error = CASE WHEN v_nuevo = 'fallida' THEN left(coalesce(p_error, 'WhatsApp no pudo entregar el mensaje'), 500) ELSE error END
    WHERE mensaje_id = p_mensaje_id
      AND (v_nuevo = 'fallida' OR array_position(v_orden, v_nuevo) > coalesce(array_position(v_orden, estado), 0));
END;
$$;

-- Ley 21.719: los avisos enviados se conservan 90 días; las incidencias (registro del trabajo) se mantienen.
CREATE FUNCTION purgar_notificaciones() RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = kotoduo, pg_temp
AS $$
DECLARE
    v_filas integer;
BEGIN
    DELETE FROM whatsapp_recibidos WHERE recibido_en < clock_timestamp() - interval '7 days';
    DELETE FROM notificaciones WHERE creada_en < clock_timestamp() - interval '90 days';
    GET DIAGNOSTICS v_filas = ROW_COUNT;
    RETURN v_filas;
END;
$$;

------------------------------------------------------------------------------
-- Privilegios de la aplicación
------------------------------------------------------------------------------
REVOKE ALL ON FUNCTION encolar_notificacion(text, bigint, jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION encolar_atrasadas() FROM PUBLIC;
REVOKE ALL ON FUNCTION resolver_incidencia(bigint, bigint, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION pedir_comentario(text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION comentar_por_whatsapp(text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION tomar_pendientes(integer) FROM PUBLIC;
REVOKE ALL ON FUNCTION registrar_envio(bigint, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION actualizar_estado_mensaje(text, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION purgar_notificaciones() FROM PUBLIC;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kotoduo_app') THEN
        GRANT SELECT ON kotoduo.incidencias, kotoduo.eventos_notificacion, kotoduo.notificaciones,
                        kotoduo.whatsapp_pendientes, kotoduo.whatsapp_recibidos TO kotoduo_app;
        GRANT INSERT ON kotoduo.whatsapp_recibidos TO kotoduo_app;
        GRANT UPDATE (telefono, whatsapp_desde) ON kotoduo.usuarios TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.encolar_atrasadas() TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.resolver_incidencia(bigint, bigint, text, text) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.pedir_comentario(text, text) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.comentar_por_whatsapp(text, text) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.tomar_pendientes(integer) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.registrar_envio(bigint, text, text) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.actualizar_estado_mensaje(text, text, text) TO kotoduo_app;
        GRANT EXECUTE ON FUNCTION kotoduo.purgar_notificaciones() TO kotoduo_app;
    END IF;
END
$$;

COMMIT;
