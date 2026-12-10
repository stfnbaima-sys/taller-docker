import datetime
import hashlib
import secrets

import psycopg
from fastapi import APIRouter, Depends, HTTPException, status

from . import auth, database
from .models import (
    ConsultaReparacionCliente,
    EstadoReparacion,
    NuevaReparacion,
    Reparacion,
    ReparacionCreada,
    ReparacionConsultable,
)


router = APIRouter()


def total_registro(lista_de_registros):
    """Devuelve el número total de registros."""
    return len(lista_de_registros)


def total_pendientes(lista_de_registros):
    """Devuelve el número de reparaciones pendientes."""
    return sum(
        1 for registro in lista_de_registros
        if registro["estado"] == "Pendiente"
    )


def crear_registro(
    matricula,
    marca,
    modelo,
    anio,
    cliente,
    telefono,
    averia,
):
    """Crea un nuevo registro de reparación."""
    return {
        "matricula": matricula,
        "marca": marca,
        "modelo": modelo,
        "anio": anio,
        "cliente": cliente,
        "telefono": telefono,
        "averia": averia,
        "estado": "Pendiente",
        "fecha_entrada": datetime.datetime.now().isoformat(),
    }


@router.post(
    "/reparaciones/consulta",
    response_model=list[ReparacionConsultable],
)
def consultar_reparaciones(documento: ConsultaReparacionCliente):
    codigo_hash = hashlib.sha256(
        documento.codigo_acceso.encode("ascii")
    ).hexdigest()
    try:
        with database.conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        r.id,
                        r.matricula,
                        r.marca,
                        r.modelo,
                        r.anio,
                        r.fecha_entrada,
                        r.fecha_salida,
                        r.estado,
                        COALESCE(
                            (
                                SELECT json_agg(
                                    json_build_object(
                                        'estado', h.estado,
                                        'fecha', h.fecha,
                                        'observacion', h.observacion
                                    )
                                    ORDER BY h.fecha, h.id
                                )
                                FROM historial_estados_reparacion h
                                WHERE h.reparacion_id = r.id
                                    AND h.visible_cliente = TRUE
                            ),
                            '[]'::json
                        ) AS historial,
                        EXISTS (
                            SELECT 1
                            FROM presupuestos p
                            WHERE p.reparacion_id = r.id
                        ) AS presupuesto_disponible,
                        (
                            SELECT p.estado
                            FROM presupuestos p
                            WHERE p.reparacion_id = r.id
                            ORDER BY p.version DESC
                            LIMIT 1
                        ) AS presupuesto_estado
                    FROM reparaciones r
                    WHERE r.dni = %s AND r.codigo_acceso_hash = %s
                    ORDER BY r.id DESC;
                    """,
                    (documento.dni, codigo_hash),
                )
                return cursor.fetchall()
    except psycopg.Error as error:
        raise database.error_de_base_de_datos(error) from error


@router.post(
    "/reparaciones",
    response_model=ReparacionCreada,
    status_code=status.HTTP_201_CREATED,
)
def crear_reparacion(
    reparacion: NuevaReparacion,
    empleado_actual: str = Depends(auth.exigir_empleado),
):
    codigo_acceso = secrets.token_urlsafe(24)
    codigo_hash = hashlib.sha256(codigo_acceso.encode("ascii")).hexdigest()
    try:
        with database.conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO reparaciones (
                        matricula,
                        marca,
                        modelo,
                        anio,
                        cliente,
                        dni,
                        telefono,
                        averia,
                        fecha_entrada,
                        estado,
                        codigo_acceso_hash
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s,
                        CURRENT_DATE, 'Pendiente', %s
                    )
                    RETURNING
                        id,
                        matricula,
                        marca,
                        modelo,
                        anio,
                        cliente,
                        telefono,
                        averia,
                        fecha_entrada,
                        fecha_salida,
                        coste,
                        estado;
                    """,
                    (
                        reparacion.matricula,
                        reparacion.marca,
                        reparacion.modelo,
                        reparacion.anio,
                        reparacion.cliente,
                        reparacion.dni,
                        reparacion.telefono,
                        reparacion.averia,
                        codigo_hash,
                    ),
                )
                creada = cursor.fetchone()
                database.insertar_evento_estado(
                    cursor,
                    creada["id"],
                    EstadoReparacion.PENDIENTE.value,
                    None,
                    True,
                    empleado_actual,
                )
                return {
                    **creada,
                    "codigo_acceso_cliente": codigo_acceso,
                }
    except psycopg.Error as error:
        raise database.error_de_base_de_datos(error) from error


@router.post(
    "/reparaciones/{reparacion_id}/codigo-cliente",
    status_code=status.HTTP_200_OK,
)
def regenerar_codigo_acceso_cliente(
    reparacion_id: int,
    _empleado_actual: str = Depends(auth.exigir_empleado),
):
    codigo_acceso = secrets.token_urlsafe(24)
    codigo_hash = hashlib.sha256(codigo_acceso.encode("ascii")).hexdigest()
    try:
        with database.conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE reparaciones
                    SET codigo_acceso_hash = %s
                    WHERE id = %s
                    RETURNING id;
                    """,
                    (codigo_hash, reparacion_id),
                )
                if cursor.fetchone() is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="La reparación no existe.",
                    )
                return {"codigo_acceso_cliente": codigo_acceso}
    except psycopg.Error as error:
        raise database.error_de_base_de_datos(error) from error
