import base64
import binascii
import hashlib
import hmac
import logging
import os
import time

import psycopg
from fastapi import HTTPException, Request, status

from . import database
from .models import CredencialesEmpleado


logger = logging.getLogger(__name__)

STAFF_USERNAME = os.getenv("STAFF_USERNAME", "").strip().lower()
STAFF_PASSWORD = os.getenv("STAFF_PASSWORD", "")
SESSION_SECRET = os.getenv("SESSION_SECRET", "")
SESSION_COOKIE_NAME = "staff_session"
SESSION_LIFETIME_SECONDS = 8 * 60 * 60
SECURE_COOKIES = os.getenv("COOKIE_SECURE", "false").lower() == "true"
PASSWORD_HASH_ITERATIONS = 600_000


def _hash_password(
    password: str,
    salt: bytes,
    iterations: int = PASSWORD_HASH_ITERATIONS,
) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )


def _autenticacion_configurada() -> bool:
    return bool(
        STAFF_USERNAME
        and STAFF_PASSWORD
        and len(SESSION_SECRET.encode("utf-8")) >= 32
    )


def _codificar_url_segura(valor: bytes) -> str:
    return base64.urlsafe_b64encode(valor).rstrip(b"=").decode("ascii")


def _decodificar_url_segura(valor: str) -> bytes:
    relleno = "=" * (-len(valor) % 4)
    return base64.urlsafe_b64decode(valor + relleno)


def _crear_sesion_empleado(username: str, ahora: int | None = None) -> str:
    expiracion = (
        int(time.time()) if ahora is None else ahora
    ) + SESSION_LIFETIME_SECONDS
    contenido = _codificar_url_segura(f"{username}|{expiracion}".encode("utf-8"))
    firma = hmac.new(
        SESSION_SECRET.encode("utf-8"),
        contenido.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{contenido}.{_codificar_url_segura(firma)}"


def _usuario_de_sesion(token: str | None, ahora: int | None = None) -> str | None:
    if not token or not _autenticacion_configurada():
        return None

    try:
        contenido, firma_codificada = token.split(".", 1)
        firma = _decodificar_url_segura(firma_codificada)
        firma_esperada = hmac.new(
            SESSION_SECRET.encode("utf-8"),
            contenido.encode("ascii"),
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(firma, firma_esperada):
            return None

        username_expiracion = _decodificar_url_segura(contenido).decode("utf-8")
        username, expiracion = username_expiracion.rsplit("|", 1)
        tiempo_actual = int(time.time()) if ahora is None else ahora
        if not username or int(expiracion) <= tiempo_actual:
            return None
        return username
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return None


def _sesion_empleado_valida(token: str | None, ahora: int | None = None) -> bool:
    return _usuario_de_sesion(token, ahora) is not None


def exigir_empleado(request: Request) -> str:
    if not _autenticacion_configurada():
        logger.error("Falta configurar el acceso de empleados en el entorno.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El acceso de empleados no está configurado.",
        )
    username = _usuario_de_sesion(request.cookies.get(SESSION_COOKIE_NAME))
    if username is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inicia sesión como empleado para continuar.",
        )
    return username


def _validar_credenciales_empleado(
    credenciales: CredencialesEmpleado,
) -> bool:
    password = credenciales.password.get_secret_value()
    if hmac.compare_digest(
        credenciales.username.encode("utf-8"),
        STAFF_USERNAME.encode("utf-8"),
    ):
        return hmac.compare_digest(password, STAFF_PASSWORD)

    try:
        with database.conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT password_hash, password_salt, password_iterations
                    FROM empleados
                    WHERE usuario = %s;
                    """,
                    (credenciales.username,),
                )
                empleado = cursor.fetchone()
    except psycopg.Error as error:
        raise database.error_de_base_de_datos(error) from error

    if empleado is None:
        _hash_password(password, b"\x00" * 16)
        return False

    try:
        salt = bytes.fromhex(empleado["password_salt"])
        password_hash = bytes.fromhex(empleado["password_hash"])
        iterations = int(empleado["password_iterations"])
        if len(salt) != 16 or len(password_hash) != 32:
            raise ValueError("Longitud incorrecta para el hash o la sal.")
        if not 100_000 <= iterations <= 2_000_000:
            raise ValueError("Número de iteraciones no permitido.")
    except (KeyError, TypeError, ValueError) as error:
        logger.error("Credenciales de empleado almacenadas con formato inválido.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No se pudo validar la cuenta de empleado.",
        ) from error

    hash_calculado = _hash_password(password, salt, iterations)
    return hmac.compare_digest(hash_calculado, password_hash)
