
CREATE TABLE IF NOT EXISTS reparaciones (
    id SERIAL PRIMARY KEY,
    matricula VARCHAR(20) NOT NULL,
    marca VARCHAR(50) NOT NULL,
    modelo VARCHAR(50) NOT NULL,
    anio INTEGER NOT NULL,
    cliente VARCHAR(100) NOT NULL,
    dni VARCHAR(9),
    telefono VARCHAR(20) NOT NULL,
    averia TEXT NOT NULL,
    fecha_entrada DATE NOT NULL,
    fecha_salida DATE,
    coste NUMERIC(10, 2),
    estado VARCHAR(30) NOT NULL
);

ALTER TABLE reparaciones
    ADD COLUMN IF NOT EXISTS dni VARCHAR(9);

INSERT INTO reparaciones (
    id, matricula, marca, modelo, anio,
    cliente, telefono, averia,
    fecha_entrada, fecha_salida, coste, estado
)
VALUES
(
    1, '1234ABC', 'Seat', 'Leon', 2018,
    'Carlos Garcia', '612345678',
    'Cambio de aceite', '2026-01-05',
    '2026-01-06', 85.50, 'Finalizado'
),
(
    2, '2345BCD', 'Volkswagen', 'Golf', 2019,
    'Laura Martinez', '623456789',
    'Cambio de embrague', '2026-01-07',
    NULL, 650.00, 'En reparacion'
)
ON CONFLICT (id) DO NOTHING;

SELECT setval(
    pg_get_serial_sequence('reparaciones', 'id'),
    COALESCE((SELECT MAX(id) FROM reparaciones), 1),
    EXISTS (SELECT 1 FROM reparaciones)
);


-- =====================================
-- RECEPCION DE VEHICULOS
-- =====================================

CREATE TABLE IF NOT EXISTS recepciones (
    id SERIAL PRIMARY KEY,

    reparacion_id INTEGER NOT NULL UNIQUE
        REFERENCES reparaciones(id),

    fecha_recepcion TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    kilometros INTEGER NOT NULL CHECK (kilometros >= 0),

    estado_llegada VARCHAR(30) NOT NULL,

    motor_arranca BOOLEAN NOT NULL,
    motor_funciona BOOLEAN NOT NULL,

    bateria_marca VARCHAR(80),
    bateria_voltaje NUMERIC(5,2)
        CHECK (bateria_voltaje IS NULL OR bateria_voltaje > 0),

    nivel_combustible VARCHAR(30),
    testigos_encendidos TEXT,
    danos_existentes TEXT,
    observaciones TEXT
);

-- =====================================
-- FOTOGRAFIAS DE RECEPCION
-- =====================================

CREATE TABLE IF NOT EXISTS fotografias_recepcion (
    id SERIAL PRIMARY KEY,

    recepcion_id INTEGER NOT NULL
        REFERENCES recepciones(id),

    zona VARCHAR(80) NOT NULL,

    archivo TEXT NOT NULL,

    fecha_foto TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =====================================
-- CUENTAS DE EMPLEADOS
-- =====================================

CREATE TABLE IF NOT EXISTS empleados (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    usuario VARCHAR(80) NOT NULL UNIQUE
        CHECK (usuario ~ '^[a-z0-9._-]{3,80}$'),
    password_hash VARCHAR(64) NOT NULL
        CHECK (password_hash ~ '^[0-9a-f]{64}$'),
    password_salt VARCHAR(32) NOT NULL
        CHECK (password_salt ~ '^[0-9a-f]{32}$'),
    password_iterations INTEGER NOT NULL
        CHECK (password_iterations BETWEEN 100000 AND 2000000),
    fecha_registro TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =====================================
-- SEGUIMIENTO, PRESUPUESTOS Y DECISIONES
-- =====================================

CREATE TABLE IF NOT EXISTS historial_estados_reparacion (
    id BIGSERIAL PRIMARY KEY,
    reparacion_id INTEGER NOT NULL REFERENCES reparaciones(id),
    estado VARCHAR(40) NOT NULL,
    observacion TEXT,
    visible_cliente BOOLEAN NOT NULL DEFAULT FALSE,
    empleado_usuario VARCHAR(80),
    fecha TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS historial_estados_reparacion_orden_fecha_idx
    ON historial_estados_reparacion (reparacion_id, fecha, id);

CREATE TABLE IF NOT EXISTS presupuestos (
    id BIGSERIAL PRIMARY KEY,
    reparacion_id INTEGER NOT NULL REFERENCES reparaciones(id),
    version INTEGER NOT NULL CHECK (version > 0),
    estado VARCHAR(12) NOT NULL
        CHECK (estado IN ('enviado', 'aceptado', 'rechazado')),
    subtotal NUMERIC(10, 2) NOT NULL CHECK (subtotal >= 0),
    iva NUMERIC(10, 2) NOT NULL CHECK (iva >= 0),
    total NUMERIC(10, 2) NOT NULL CHECK (total >= 0),
    codigo_hash VARCHAR(64) NOT NULL UNIQUE
        CHECK (codigo_hash ~ '^[0-9a-f]{64}$'),
    fecha_envio TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    fecha_decision TIMESTAMPTZ,
    firma_png BYTEA,
    UNIQUE (reparacion_id, version),
    CHECK (
        (estado = 'enviado' AND fecha_decision IS NULL AND firma_png IS NULL)
        OR
        (estado IN ('aceptado', 'rechazado')
            AND fecha_decision IS NOT NULL AND firma_png IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS presupuesto_lineas (
    id BIGSERIAL PRIMARY KEY,
    presupuesto_id BIGINT NOT NULL REFERENCES presupuestos(id),
    descripcion VARCHAR(200) NOT NULL,
    coste NUMERIC(10, 2) NOT NULL CHECK (coste > 0)
);

CREATE INDEX IF NOT EXISTS presupuesto_lineas_presupuesto_idx
    ON presupuesto_lineas (presupuesto_id, id);

UPDATE reparaciones
SET estado = CASE lower(btrim(estado))
    WHEN 'pendiente' THEN 'Pendiente'
    WHEN 'en diagnostico' THEN 'En diagnóstico'
    WHEN 'en diagnóstico' THEN 'En diagnóstico'
    WHEN 'presupuesto enviado' THEN 'Presupuesto enviado'
    WHEN 'presupuesto aceptado' THEN 'Presupuesto aceptado'
    WHEN 'presupuesto rechazado' THEN 'Presupuesto rechazado'
    WHEN 'en reparacion' THEN 'En reparación'
    WHEN 'en reparación' THEN 'En reparación'
    WHEN 'finalizado' THEN 'Finalizado'
    WHEN 'entregado' THEN 'Entregado'
    ELSE estado
END;

INSERT INTO historial_estados_reparacion (
    reparacion_id,
    estado,
    visible_cliente,
    empleado_usuario
)
SELECT id, estado, TRUE, 'sistema'
FROM reparaciones r
WHERE NOT EXISTS (
    SELECT 1
    FROM historial_estados_reparacion h
    WHERE h.reparacion_id = r.id
);
