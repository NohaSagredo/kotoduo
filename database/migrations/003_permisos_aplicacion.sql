-- Kotoduo · Migración 003
-- Cuenta de la aplicación con mínimo privilegio. El propietario del esquema
-- (usuario de migraciones) no se usa desde la API.
--
-- La contraseña de kotoduo_app se asigna fuera de este archivo
-- (database/init/00_inicializar.sh) para no guardarla en el repositorio.
BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kotoduo_app') THEN
        CREATE ROLE kotoduo_app NOLOGIN;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA kotoduo TO kotoduo_app;

-- Lectura general para consultas y tablero.
GRANT SELECT ON ALL TABLES IN SCHEMA kotoduo TO kotoduo_app;

-- Escritura acotada a lo que la aplicación necesita.
GRANT INSERT, UPDATE (nombre, password_hash, rol_id, activo, area_id) ON kotoduo.usuarios TO kotoduo_app;
GRANT INSERT, UPDATE (nombre, activa) ON kotoduo.areas TO kotoduo_app;
GRANT INSERT, UPDATE (descripcion, cliente, fecha_compromiso) ON kotoduo.ordenes_trabajo TO kotoduo_app;
GRANT INSERT ON kotoduo.lineas_orden TO kotoduo_app;
-- El estado NO figura: solo cambia mediante cambiar_estado_etapa().
GRANT INSERT, UPDATE (actividad, area_id, responsable_id, posicion), DELETE ON kotoduo.etapas_orden TO kotoduo_app;
GRANT INSERT, DELETE ON kotoduo.sesiones TO kotoduo_app;
GRANT INSERT, DELETE ON kotoduo.intentos_acceso TO kotoduo_app;
GRANT INSERT ON kotoduo.auditoria TO kotoduo_app;
-- historial_etapas y disenos: sin INSERT/UPDATE directo; solo mediante funciones.

GRANT USAGE ON ALL SEQUENCES IN SCHEMA kotoduo TO kotoduo_app;

GRANT EXECUTE ON FUNCTION kotoduo.cambiar_estado_etapa(bigint, text, bigint, text) TO kotoduo_app;
GRANT EXECUTE ON FUNCTION kotoduo.registrar_diseno(bigint, bigint, text, text) TO kotoduo_app;
GRANT EXECUTE ON FUNCTION kotoduo.revisar_diseno(bigint, text, bigint, text) TO kotoduo_app;
GRANT EXECUTE ON FUNCTION kotoduo.estado_diseno(bigint) TO kotoduo_app;

-- Las funciones SECURITY DEFINER no deben ser invocables por cualquiera.
REVOKE ALL ON FUNCTION kotoduo.registrar_diseno(bigint, bigint, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION kotoduo.revisar_diseno(bigint, text, bigint, text) FROM PUBLIC;

COMMIT;
