import hmac
import logging
import secrets

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from . import auth, database
from .models import (
    CredencialesEmpleado,
    EmpleadoRegistrado,
    RegistroEmpleado,
)


logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/auth/login")
def iniciar_sesion_empleado(
    credenciales: CredencialesEmpleado,
    response: Response,
):
    if not auth._autenticacion_configurada():
        logger.error("Falta configurar el acceso de empleados en el entorno.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El acceso de empleados no está configurado.",
        )

    if not auth._validar_credenciales_empleado(credenciales):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos.",
        )

    response.set_cookie(
        key=auth.SESSION_COOKIE_NAME,
        value=auth._crear_sesion_empleado(credenciales.username),
        max_age=auth.SESSION_LIFETIME_SECONDS,
        httponly=True,
        secure=auth.SECURE_COOKIES,
        samesite="strict",
        path="/",
    )
    return {"message": "Sesión iniciada."}


@router.post(
    "/auth/register",
    response_model=EmpleadoRegistrado,
    status_code=status.HTTP_201_CREATED,
)
def registrar_empleado(
    empleado: RegistroEmpleado,
    _empleado_actual: str = Depends(auth.exigir_empleado),
):
    if hmac.compare_digest(
        empleado.usuario.encode("utf-8"),
        auth.STAFF_USERNAME.encode("utf-8"),
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese usuario está reservado para la cuenta inicial del taller.",
        )

    salt = secrets.token_bytes(16)
    password_hash = auth._hash_password(
        empleado.password.get_secret_value(),
        salt,
    )

    try:
        with database.conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO empleados (
                        nombre,
                        usuario,
                        password_hash,
                        password_salt,
                        password_iterations
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id, nombre, usuario, fecha_registro;
                    """,
                    (
                        empleado.nombre,
                        empleado.usuario,
                        password_hash.hex(),
                        salt.hex(),
                        auth.PASSWORD_HASH_ITERATIONS,
                    ),
                )
                return cursor.fetchone()
    except psycopg.errors.UniqueViolation as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un empleado con ese usuario.",
        ) from error
    except psycopg.Error as error:
        raise database.error_de_base_de_datos(error) from error


@router.post("/auth/logout")
def cerrar_sesion_empleado(response: Response):
    response.delete_cookie(
        key=auth.SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=auth.SECURE_COOKIES,
        samesite="strict",
    )
    return {"message": "Sesión cerrada."}


@router.get("/auth/verify", status_code=status.HTTP_204_NO_CONTENT)
def verificar_sesion_empleado(request: Request):
    auth.exigir_empleado(request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
