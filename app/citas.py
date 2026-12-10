import psycopg
from fastapi import APIRouter, Depends, HTTPException, status

from . import auth, database
from .models import CitaRegistrada, CambioEstadoCita, SolicitudCita


router = APIRouter()


@router.post(
    "/citas/solicitar",
    response_model=CitaRegistrada,
    status_code=status.HTTP_201_CREATED,
)
def solicitar_cita(solicitud: SolicitudCita):
    try:
        with database.conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO citas (
                        nombre,
                        dni,
                        telefono,
                        matricula,
                        marca,
                        modelo,
                        fecha,
                        hora,
                        motivo
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING
                        id,
                        nombre,
                        dni,
                        telefono,
                        matricula,
                        marca,
                        modelo,
                        fecha,
                        hora,
                        motivo,
                        estado,
                        creada_en;
                    """,
                    (
                        solicitud.nombre,
                        solicitud.dni,
                        solicitud.telefono,
                        solicitud.matricula,
                        solicitud.marca,
                        solicitud.modelo,
                        solicitud.fecha,
                        solicitud.hora,
                        solicitud.motivo,
                    ),
                )
                return cursor.fetchone()
    except psycopg.Error as error:
        raise database.error_de_base_de_datos(error) from error


@router.get(
    "/citas",
    response_model=list[CitaRegistrada],
    dependencies=[Depends(auth.exigir_empleado)],
)
def listar_citas():
    try:
        with database.conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        id,
                        nombre,
                        dni,
                        telefono,
                        matricula,
                        marca,
                        modelo,
                        fecha,
                        hora,
                        motivo,
                        estado,
                        creada_en
                    FROM citas
                    WHERE estado = 'solicitada'
                    ORDER BY fecha, hora, creada_en;
                    """
                )
                return cursor.fetchall()
    except psycopg.Error as error:
        raise database.error_de_base_de_datos(error) from error


@router.patch(
    "/citas/{cita_id}",
    response_model=CitaRegistrada,
)
def gestionar_cita(
    cita_id: int,
    cambio: CambioEstadoCita,
    empleado_actual: str = Depends(auth.exigir_empleado),
):
    try:
        with database.conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    "SELECT estado FROM citas WHERE id = %s FOR UPDATE;",
                    (cita_id,),
                )
                cita = cursor.fetchone()
                if cita is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="La solicitud de cita no existe.",
                    )
                if cita["estado"] != "solicitada":
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Esta solicitud de cita ya ha sido gestionada.",
                    )

                cursor.execute(
                    """
                    UPDATE citas
                    SET
                        estado = %s,
                        gestionada_por = %s,
                        gestionada_en = NOW()
                    WHERE id = %s
                    RETURNING
                        id,
                        nombre,
                        dni,
                        telefono,
                        matricula,
                        marca,
                        modelo,
                        fecha,
                        hora,
                        motivo,
                        estado,
                        creada_en;
                    """,
                    (cambio.estado, empleado_actual, cita_id),
                )
                return cursor.fetchone()
    except psycopg.Error as error:
        raise database.error_de_base_de_datos(error) from error
