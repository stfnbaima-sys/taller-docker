BEGIN;

ALTER TABLE reparaciones
    ADD COLUMN IF NOT EXISTS codigo_acceso_hash VARCHAR(64)
        CHECK (
            codigo_acceso_hash IS NULL
            OR codigo_acceso_hash ~ '^[0-9a-f]{64}$'
        );

CREATE TABLE IF NOT EXISTS citas (
    id BIGSERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    dni VARCHAR(9) NOT NULL,
    telefono VARCHAR(20) NOT NULL,
    matricula VARCHAR(20) NOT NULL,
    marca VARCHAR(50) NOT NULL,
    modelo VARCHAR(50) NOT NULL,
    fecha DATE NOT NULL,
    hora TIME NOT NULL,
    motivo VARCHAR(1000) NOT NULL,
    estado VARCHAR(12) NOT NULL DEFAULT 'solicitada'
        CHECK (estado IN ('solicitada', 'confirmada', 'rechazada')),
    creada_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    gestionada_por VARCHAR(80),
    gestionada_en TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS citas_estado_fecha_hora_idx
    ON citas (estado, fecha, hora);

CREATE TABLE IF NOT EXISTS secuencias_facturas (
    anio INTEGER PRIMARY KEY,
    ultimo_numero INTEGER NOT NULL CHECK (ultimo_numero > 0)
);

CREATE TABLE IF NOT EXISTS facturas (
    id BIGSERIAL PRIMARY KEY,
    numero VARCHAR(20) NOT NULL UNIQUE,
    reparacion_id INTEGER NOT NULL REFERENCES reparaciones(id)
        ON DELETE RESTRICT,
    cliente VARCHAR(100) NOT NULL,
    dni VARCHAR(9) NOT NULL,
    direccion_facturacion VARCHAR(250) NOT NULL,
    emisor_nombre VARCHAR(150) NOT NULL,
    emisor_nif VARCHAR(30) NOT NULL DEFAULT '',
    emisor_direccion VARCHAR(250) NOT NULL DEFAULT '',
    subtotal NUMERIC(10, 2) NOT NULL CHECK (subtotal >= 0),
    iva NUMERIC(10, 2) NOT NULL CHECK (iva >= 0),
    total NUMERIC(10, 2) NOT NULL CHECK (total = subtotal + iva),
    fecha_emision TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    emitida_por VARCHAR(80) NOT NULL
);

CREATE INDEX IF NOT EXISTS facturas_reparacion_fecha_idx
    ON facturas (reparacion_id, fecha_emision, id);

CREATE TABLE IF NOT EXISTS factura_lineas (
    id BIGSERIAL PRIMARY KEY,
    factura_id BIGINT NOT NULL REFERENCES facturas(id)
        ON DELETE RESTRICT,
    tipo VARCHAR(12) NOT NULL CHECK (tipo IN ('mano_obra', 'material')),
    descripcion VARCHAR(200) NOT NULL,
    cantidad NUMERIC(8, 2) NOT NULL CHECK (cantidad > 0),
    precio_unitario NUMERIC(10, 2) NOT NULL CHECK (precio_unitario > 0),
    iva_porcentaje NUMERIC(5, 2) NOT NULL
        CHECK (iva_porcentaje BETWEEN 0 AND 100),
    subtotal NUMERIC(10, 2) NOT NULL CHECK (subtotal >= 0),
    iva NUMERIC(10, 2) NOT NULL CHECK (iva >= 0),
    total NUMERIC(10, 2) NOT NULL CHECK (total = subtotal + iva)
);

CREATE INDEX IF NOT EXISTS factura_lineas_factura_idx
    ON factura_lineas (factura_id, id);

COMMIT;
