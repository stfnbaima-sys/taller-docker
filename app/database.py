import logging
import os

import psycopg
from fastapi import HTTPException, status
from psycopg.rows import dict_row


logger = logging.getLogger(__name__)


def conectar_bd():
    return psycopg.connect(
        host=os.getenv("DB_HOST", "db"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        row_factory=dict_row,
    )


def error_de_base_de_datos(error: psycopg.Error) -> HTTPException:
    logger.error(
        "Error al acceder a PostgreSQL",
        exc_info=(type(error), error, error.__traceback__),
    )

    if isinstance(error, psycopg.OperationalError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La base de datos no está disponible.",
        )

    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="No se pudo completar la operación en la base de datos.",
    )


def insertar_evento_estado(
    cursor,
    reparacion_id: int,
    estado: str,
    observacion: str | None,
    visible_cliente: bool,
    empleado_usuario: str | None,
) -> dict:
    cursor.execute(
        """
        INSERT INTO historial_estados_reparacion (
            reparacion_id,
            estado,
            observacion,
            visible_cliente,
            empleado_usuario
        )
        VALUES (%s, %s, %s, %s, %s)
        RETURNING estado, fecha, observacion, visible_cliente, empleado_usuario;
        """,
        (
            reparacion_id,
            estado,
            observacion,
            visible_cliente,
            empleado_usuario,
        ),
    )
    return cursor.fetchone()
