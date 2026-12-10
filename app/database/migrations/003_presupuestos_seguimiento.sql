BEGIN;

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

COMMIT;
