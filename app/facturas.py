import os
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

import psycopg
from fastapi import APIRouter, Depends, HTTPException, status

from . import auth, database
from .models import CrearFactura, FacturaLineaEntrada, FacturaRegistrada


router = APIRouter()


def _calcular_lineas_factura(
    lineas: list[FacturaLineaEntrada],
) -> tuple[list[dict], Decimal, Decimal, Decimal]:
    lineas_calculadas = []
    subtotal_total = Decimal("0.00")
    iva_total = Decimal("0.00")

    for linea in lineas:
        subtotal = (linea.cantidad * linea.precio_unitario).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
        iva = (subtotal * linea.iva_porcentaje / Decimal("100")).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
        total = subtotal + iva
        lineas_calculadas.append(
            {
                "tipo": linea.tipo,
                "descripcion": linea.descripcion,
                "cantidad": linea.cantidad,
                "precio_unitario": linea.precio_unitario,
                "iva_porcentaje": linea.iva_porcentaje,
                "subtotal": subtotal,
                "iva": iva,
                "total": total,
            }
        )
        subtotal_total += subtotal
        iva_total += iva

    total_factura = subtotal_total + iva_total
    limite = Decimal("99999999.99")
    if subtotal_total > limite or iva_total > limite or total_factura > limite:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El total de la factura supera el máximo permitido.",
        )

    return lineas_calculadas, subtotal_total, iva_total, total_factura


def _obtener_lineas_factura(cursor, factura_id: int) -> list[dict]:
    cursor.execute(
        """
        SELECT
            tipo,
            descripcion,
            cantidad,
            precio_unitario,
            iva_porcentaje,
            subtotal,
            iva,
            total
        FROM factura_lineas
        WHERE factura_id = %s
        ORDER BY id;
        """,
        (factura_id,),
    )
    return cursor.fetchall()


@router.get(
    "/reparaciones/{reparacion_id}/facturas",
    response_model=list[FacturaRegistrada],
    dependencies=[Depends(auth.exigir_empleado)],
)
def listar_facturas_reparacion(reparacion_id: int):
    try:
        with database.conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    "SELECT id FROM reparaciones WHERE id = %s;",
                    (reparacion_id,),
                )
                if cursor.fetchone() is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="La reparación no existe.",
                    )

                cursor.execute(
                    """
                    SELECT
                        id,
                        numero,
                        reparacion_id,
                        cliente,
                        dni,
                        direccion_facturacion,
                        emisor_nombre,
                        emisor_nif,
                        emisor_direccion,
                        subtotal,
                        iva,
                        total,
                        fecha_emision,
                        emitida_por
                    FROM facturas
                    WHERE reparacion_id = %s
                    ORDER BY fecha_emision DESC, id DESC;
                    """,
                    (reparacion_id,),
                )
                facturas = cursor.fetchall()
                for factura in facturas:
                    factura["lineas"] = _obtener_lineas_factura(
                        cursor,
                        factura["id"],
                    )
                return facturas
    except psycopg.Error as error:
        raise database.error_de_base_de_datos(error) from error


@router.post(
    "/reparaciones/{reparacion_id}/facturas",
    response_model=FacturaRegistrada,
    status_code=status.HTTP_201_CREATED,
)
def crear_factura(
    reparacion_id: int,
    factura: CrearFactura,
    empleado_actual: str = Depends(auth.exigir_empleado),
):
    lineas, subtotal, iva, total = _calcular_lineas_factura(factura.lineas)
    emisor_nombre = os.getenv("TALLER_NOMBRE", "Taller").strip() or "Taller"
    emisor_nif = os.getenv("TALLER_NIF", "").strip()
    emisor_direccion = os.getenv("TALLER_DIRECCION", "").strip()

    try:
        with database.conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    "SELECT id FROM reparaciones WHERE id = %s FOR UPDATE;",
                    (reparacion_id,),
                )
                if cursor.fetchone() is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="La reparación no existe.",
                    )

                anio = date.today().year
                cursor.execute(
                    """
                    INSERT INTO secuencias_facturas (anio, ultimo_numero)
                    VALUES (%s, 1)
                    ON CONFLICT (anio)
                    DO UPDATE SET
                        ultimo_numero = secuencias_facturas.ultimo_numero + 1
                    RETURNING ultimo_numero;
                    """,
                    (anio,),
                )
                numero_secuencia = cursor.fetchone()["ultimo_numero"]
                numero = f"F-{anio}-{numero_secuencia:05d}"

                cursor.execute(
                    """
                    INSERT INTO facturas (
                        numero,
                        reparacion_id,
                        cliente,
                        dni,
                        direccion_facturacion,
                        emisor_nombre,
                        emisor_nif,
                        emisor_direccion,
                        subtotal,
                        iva,
                        total,
                        emitida_por
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING
                        id,
                        numero,
                        reparacion_id,
                        cliente,
                        dni,
                        direccion_facturacion,
                        emisor_nombre,
                        emisor_nif,
                        emisor_direccion,
                        subtotal,
                        iva,
                        total,
                        fecha_emision,
                        emitida_por;
                    """,
                    (
                        numero,
                        reparacion_id,
                        factura.cliente,
                        factura.dni,
                        factura.direccion_facturacion,
                        emisor_nombre,
                        emisor_nif,
                        emisor_direccion,
                        subtotal,
                        iva,
                        total,
                        empleado_actual,
                    ),
                )
                creada = cursor.fetchone()

                for linea in lineas:
                    cursor.execute(
                        """
                        INSERT INTO factura_lineas (
                            factura_id,
                            tipo,
                            descripcion,
                            cantidad,
                            precio_unitario,
                            iva_porcentaje,
                            subtotal,
                            iva,
                            total
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                        """,
                        (
                            creada["id"],
                            linea["tipo"],
                            linea["descripcion"],
                            linea["cantidad"],
                            linea["precio_unitario"],
                            linea["iva_porcentaje"],
                            linea["subtotal"],
                            linea["iva"],
                            linea["total"],
                        ),
                    )

                creada["lineas"] = lineas
                return creada
    except psycopg.Error as error:
        raise database.error_de_base_de_datos(error) from error
