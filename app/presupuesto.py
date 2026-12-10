import base64
import binascii
import hashlib
import secrets
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response, status

from . import auth, database
from .models import (
    ConsultarPresupuestoCliente,
    DecidirPresupuestoCliente,
    EstadoReparacion,
    LineaPresupuestoEntrada,
    PresupuestoCliente,
)


router = APIRouter()
conectar_bd = database.conectar_bd
error_de_base_de_datos = database.error_de_base_de_datos
exigir_empleado = auth.exigir_empleado
_insertar_evento_estado = database.insertar_evento_estado

def _calcular_importes_presupuesto(
    lineas: list[LineaPresupuestoEntrada],
) -> tuple[Decimal, Decimal, Decimal]:
    subtotal = sum((linea.coste for linea in lineas), Decimal("0.00"))
    iva = (subtotal * Decimal("0.21")).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )
    total = subtotal + iva
    if total > Decimal("99999999.99"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El total del presupuesto supera el máximo permitido.",
        )
    return subtotal, iva, total


def _decodificar_firma_png(firma_png: str) -> bytes:
    prefijo, separador, contenido = firma_png.partition(",")
    if prefijo != "data:image/png;base64" or not separador:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La firma debe ser una imagen PNG válida.",
        )

    try:
        firma = base64.b64decode(contenido, validate=True)
    except (binascii.Error, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La firma debe ser una imagen PNG válida.",
        ) from error

    if (
        len(firma) < 64
        or len(firma) > 200_000
        or not firma.startswith(b"\x89PNG\r\n\x1a\n")
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La firma debe ser una imagen PNG válida.",
        )
    return firma


def _cargar_presupuesto_cliente(
    cursor,
    dni: str,
    codigo_hash: str,
) -> dict:
    cursor.execute(
        """
        SELECT
            p.id,
            p.reparacion_id,
            p.version,
            p.estado,
            r.matricula,
            r.marca,
            r.modelo,
            p.subtotal,
            p.iva,
            p.total,
            p.fecha_envio,
            p.fecha_decision
        FROM presupuestos p
        JOIN reparaciones r ON r.id = p.reparacion_id
        WHERE r.dni = %s AND p.codigo_hash = %s;
        """,
        (dni, codigo_hash),
    )
    presupuesto = cursor.fetchone()
    if presupuesto is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos un presupuesto con esos datos.",
        )

    cursor.execute(
        """
        SELECT descripcion, coste
        FROM presupuesto_lineas
        WHERE presupuesto_id = %s
        ORDER BY id;
        """,
        (presupuesto["id"],),
    )
    presupuesto["lineas"] = cursor.fetchall()
    return presupuesto


def _codigo_presupuesto_hash(codigo: str) -> str:
    return hashlib.sha256(codigo.encode("ascii")).hexdigest()


@router.post(
    "/presupuestos/consulta",
    response_model=PresupuestoCliente,
)
def consultar_presupuesto_cliente(documento: ConsultarPresupuestoCliente):
    try:
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                return _cargar_presupuesto_cliente(
                    cursor,
                    documento.dni,
                    _codigo_presupuesto_hash(documento.codigo),
                )
    except psycopg.Error as error:
        raise error_de_base_de_datos(error) from error


@router.post(
    "/presupuestos/decision",
    response_model=PresupuestoCliente,
)
def decidir_presupuesto_cliente(decision: DecidirPresupuestoCliente):
    firma = _decodificar_firma_png(decision.firma_png)
    codigo_hash = _codigo_presupuesto_hash(decision.codigo)
    nuevo_estado = (
        EstadoReparacion.PRESUPUESTO_ACEPTADO.value
        if decision.decision == "aceptado"
        else EstadoReparacion.PRESUPUESTO_RECHAZADO.value
    )

    try:
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT p.id, p.reparacion_id, p.version, p.estado
                    FROM presupuestos p
                    JOIN reparaciones r ON r.id = p.reparacion_id
                    WHERE r.dni = %s AND p.codigo_hash = %s
                    FOR UPDATE OF p;
                    """,
                    (decision.dni, codigo_hash),
                )
                presupuesto = cursor.fetchone()
                if presupuesto is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="No encontramos un presupuesto con esos datos.",
                    )
                if presupuesto["estado"] != "enviado":
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Este presupuesto ya tiene una respuesta registrada.",
                    )

                cursor.execute(
                    """
                    UPDATE presupuestos
                    SET estado = %s, fecha_decision = NOW(), firma_png = %s
                    WHERE id = %s;
                    """,
                    (decision.decision, firma, presupuesto["id"]),
                )
                cursor.execute(
                    """
                    UPDATE reparaciones
                    SET estado = %s
                    WHERE id = %s;
                    """,
                    (nuevo_estado, presupuesto["reparacion_id"]),
                )
                _insertar_evento_estado(
                    cursor,
                    presupuesto["reparacion_id"],
                    nuevo_estado,
                    f"El cliente ha {decision.decision} el presupuesto {presupuesto['version']}.",
                    True,
                    None,
                )
                return _cargar_presupuesto_cliente(
                    cursor,
                    decision.dni,
                    codigo_hash,
                )
    except psycopg.Error as error:
        raise error_de_base_de_datos(error) from error


@router.post(
    "/presupuestos/{presupuesto_id}/codigo",
    dependencies=[Depends(exigir_empleado)],
)
def regenerar_codigo_presupuesto(presupuesto_id: int):
    codigo = secrets.token_urlsafe(24)
    try:
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT estado
                    FROM presupuestos
                    WHERE id = %s
                    FOR UPDATE;
                    """,
                    (presupuesto_id,),
                )
                presupuesto = cursor.fetchone()
                if presupuesto is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="El presupuesto no existe.",
                    )
                if presupuesto["estado"] != "enviado":
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Solo se puede regenerar el código de un presupuesto pendiente.",
                    )
                cursor.execute(
                    "UPDATE presupuestos SET codigo_hash = %s WHERE id = %s;",
                    (_codigo_presupuesto_hash(codigo), presupuesto_id),
                )
                return {"codigo_acceso": codigo}
    except psycopg.Error as error:
        raise error_de_base_de_datos(error) from error


@router.get(
    "/presupuestos/{presupuesto_id}/firma",
    dependencies=[Depends(exigir_empleado)],
)
def obtener_firma_presupuesto(presupuesto_id: int):
    try:
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    "SELECT firma_png FROM presupuestos WHERE id = %s;",
                    (presupuesto_id,),
                )
                presupuesto = cursor.fetchone()
                if presupuesto is None or presupuesto["firma_png"] is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="No hay una firma registrada para este presupuesto.",
                    )
                return Response(
                    content=presupuesto["firma_png"],
                    media_type="image/png",
                    headers={"Cache-Control": "no-store"},
                )
    except psycopg.Error as error:
        raise error_de_base_de_datos(error) from error

