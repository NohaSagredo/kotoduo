-- Kotoduo · Migración 005
-- Hallazgo de la prueba CP-BD-06: la clave foránea usuarios.rol_id (migración 001)
-- no tenía índice. Sin él, filtrar personas por rol y validar el ON DELETE RESTRICT
-- de roles recorren toda la tabla de usuarios.
BEGIN;
CREATE INDEX usuarios_rol_idx ON kotoduo.usuarios (rol_id);
COMMIT;
