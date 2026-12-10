BEGIN;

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

COMMIT;
