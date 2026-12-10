INSERT INTO reparaciones (
    id,
    matricula,
    marca,
    modelo,
    anio,
    cliente,
    dni,
    telefono,
    averia,
    fecha_entrada,
    estado
)
VALUES (
    3,
    'DEMO123',
    'Demo',
    'Prueba',
    2022,
    'Cliente de demostración',
    'X0000000A',
    '600000000',
    'Revisión y cambio de filtro',
    CURRENT_DATE,
    'Presupuesto enviado'
)
ON CONFLICT (id) DO NOTHING;

SELECT setval(
    pg_get_serial_sequence('reparaciones', 'id'),
    COALESCE((SELECT MAX(id) FROM reparaciones), 1),
    EXISTS (SELECT 1 FROM reparaciones)
);

INSERT INTO historial_estados_reparacion (
    reparacion_id,
    estado,
    observacion,
    visible_cliente,
    empleado_usuario
)
SELECT
    3,
    'Presupuesto enviado',
    'Presupuesto de demostración disponible.',
    TRUE,
    'demo-admin'
WHERE NOT EXISTS (
    SELECT 1
    FROM historial_estados_reparacion
    WHERE reparacion_id = 3
);

INSERT INTO presupuestos (
    reparacion_id,
    version,
    estado,
    subtotal,
    iva,
    total,
    codigo_hash
)
VALUES (
    3,
    1,
    'enviado',
    85.00,
    17.85,
    102.85,
    '3cd849bebdd3074548eee7d241644badac930004c7cc1df7a9af2629ce4ac8c0'
)
ON CONFLICT (reparacion_id, version) DO NOTHING;

INSERT INTO presupuesto_lineas (presupuesto_id, descripcion, coste)
SELECT id, 'Revisión general', 35.00
FROM presupuestos
WHERE reparacion_id = 3 AND version = 1
ON CONFLICT DO NOTHING;

INSERT INTO presupuesto_lineas (presupuesto_id, descripcion, coste)
SELECT id, 'Cambio de filtro', 50.00
FROM presupuestos
WHERE reparacion_id = 3 AND version = 1
ON CONFLICT DO NOTHING;
