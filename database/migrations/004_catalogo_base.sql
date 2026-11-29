-- Kotoduo · Migración 004
-- Catálogo base: áreas productivas y rutas modelo por tipo de trabajo, tomadas de
-- los procesos descritos en los antecedentes (bordado, sublimación, letreros,
-- grabado, impresión gran formato). Son propuestas editables por migración y
-- deben validarse con la encargada de producción.
BEGIN;

SET LOCAL search_path = kotoduo, pg_temp;

INSERT INTO areas (codigo, nombre) VALUES
    ('DIS', 'Diseño'),
    ('BOR', 'Bordado'),
    ('SUB', 'Sublimación'),
    ('IMP', 'Impresión gran formato'),
    ('CON', 'Confección'),
    ('GRA', 'Grabado'),
    ('TER', 'Terminaciones'),
    ('INS', 'Instalación'),
    ('DES', 'Despacho');

INSERT INTO tipos_trabajo (codigo, nombre, requiere_diseno) VALUES
    ('BORDADO', 'Bordado industrial', true),
    ('SUBLIMACION', 'Sublimación textil', true),
    ('LETRERO', 'Letrero e impresión gran formato', true),
    ('GRABADO', 'Grabado sobre soporte', true),
    ('CONFECCION', 'Confección sin personalización', false);

INSERT INTO plantilla_etapas (tipo_trabajo_id, posicion, actividad, area_id)
SELECT t.id, p.posicion, p.actividad, a.id
FROM (VALUES
    ('BORDADO', 10, 'Preparar matriz y cargar diseño en bordadora', 'BOR'),
    ('BORDADO', 20, 'Bordar prendas', 'BOR'),
    ('BORDADO', 30, 'Revisar calidad y cortar hilos', 'TER'),
    ('BORDADO', 40, 'Embalar y dejar listo para retiro', 'DES'),
    ('SUBLIMACION', 10, 'Imprimir papel de transferencia', 'SUB'),
    ('SUBLIMACION', 20, 'Planchar y transferir', 'SUB'),
    ('SUBLIMACION', 30, 'Confeccionar prendas', 'CON'),
    ('SUBLIMACION', 40, 'Revisar calidad y doblar', 'TER'),
    ('SUBLIMACION', 50, 'Embalar y dejar listo para retiro', 'DES'),
    ('LETRERO', 10, 'Imprimir en gran formato', 'IMP'),
    ('LETRERO', 20, 'Laminar y montar en estructura', 'TER'),
    ('LETRERO', 30, 'Instalar en terreno', 'INS'),
    ('GRABADO', 10, 'Grabar piezas', 'GRA'),
    ('GRABADO', 20, 'Limpiar y revisar terminación', 'TER'),
    ('GRABADO', 30, 'Embalar y dejar listo para retiro', 'DES'),
    ('CONFECCION', 10, 'Cortar tela', 'CON'),
    ('CONFECCION', 20, 'Confeccionar prendas', 'CON'),
    ('CONFECCION', 30, 'Revisar calidad y doblar', 'TER'),
    ('CONFECCION', 40, 'Embalar y dejar listo para retiro', 'DES')
) AS p(tipo, posicion, actividad, area)
JOIN tipos_trabajo t ON t.codigo = p.tipo
JOIN areas a ON a.codigo = p.area;

COMMIT;
