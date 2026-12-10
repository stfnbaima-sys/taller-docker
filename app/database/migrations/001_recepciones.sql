BEGIN;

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

CREATE TABLE IF NOT EXISTS fotografias_recepcion (
    id SERIAL PRIMARY KEY,
    recepcion_id INTEGER NOT NULL
        REFERENCES recepciones(id),
    zona VARCHAR(80) NOT NULL,
    archivo TEXT NOT NULL,
    fecha_foto TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMIT;
