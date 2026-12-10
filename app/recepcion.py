import logging
import mimetypes
import os
import secrets
from pathlib import Path
from uuid import uuid4

import psycopg
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from . import auth, database
from .presupuesto import (
    _calcular_importes_presupuesto,
    _codigo_presupuesto_hash,
)
from .models import (
    CambioEstado,
    CrearPresupuesto,
    EstadoEmpleado,
    EstadoReparacion,
    FotografiaRecepcionRegistrada,
    PresupuestoCreado,
    RecepcionRegistrada,
    RecepcionResumen,
    RecepcionVehiculo,
    Reparacion,
    SeguimientoReparacionEmpleado,
)


logger = logging.getLogger(__name__)
router = APIRouter()
PHOTO_STORAGE_DIR = Path(os.getenv("PHOTO_STORAGE_DIR", "/data/recepciones"))
MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_PHOTOS_PER_UPLOAD = 10
conectar_bd = database.conectar_bd
error_de_base_de_datos = database.error_de_base_de_datos
_insertar_evento_estado = database.insertar_evento_estado
exigir_empleado = auth.exigir_empleado


@router.get(
    "/reparaciones",
    response_model=list[Reparacion],
    dependencies=[Depends(exigir_empleado)],
)
def listar_reparaciones():
    try:
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute("""
                    SELECT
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
                        estado
                    FROM reparaciones
                    ORDER BY id;
                """)
                return cursor.fetchall()
    except psycopg.Error as error:
        raise error_de_base_de_datos(error) from error


@router.get(
    "/reparaciones/{reparacion_id}/seguimiento",
    response_model=SeguimientoReparacionEmpleado,
    dependencies=[Depends(exigir_empleado)],
)
def obtener_seguimiento_reparacion(reparacion_id: int):
    try:
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        id,
                        matricula,
                        marca,
                        modelo,
                        anio,
                        estado,
                        cliente,
                        dni
                    FROM reparaciones
                    WHERE id = %s;
                    """,
                    (reparacion_id,),
                )
                reparacion = cursor.fetchone()
                if reparacion is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="La reparación no existe.",
                    )

                cursor.execute(
                    """
                    SELECT
                        estado,
                        fecha,
                        observacion,
                        visible_cliente,
                        empleado_usuario
                    FROM historial_estados_reparacion
                    WHERE reparacion_id = %s
                    ORDER BY fecha, id;
                    """,
                    (reparacion_id,),
                )
                reparacion["historial"] = cursor.fetchall()

                cursor.execute(
                    """
                    SELECT
                        id,
                        version,
                        estado,
                        subtotal,
                        iva,
                        total,
                        fecha_envio,
                        fecha_decision,
                        firma_png IS NOT NULL AS firma_disponible
                    FROM presupuestos
                    WHERE reparacion_id = %s
                    ORDER BY version DESC;
                    """,
                    (reparacion_id,),
                )
                presupuestos = cursor.fetchall()

                if presupuestos:
                    ids_presupuestos = [presupuesto["id"] for presupuesto in presupuestos]
                    cursor.execute(
                        """
                        SELECT presupuesto_id, descripcion, coste
                        FROM presupuesto_lineas
                        WHERE presupuesto_id = ANY(%s)
                        ORDER BY presupuesto_id, id;
                        """,
                        (ids_presupuestos,),
                    )
                    lineas_por_presupuesto: dict[int, list[dict]] = {
                        presupuesto_id: [] for presupuesto_id in ids_presupuestos
                    }
                    for linea in cursor.fetchall():
                        lineas_por_presupuesto[linea["presupuesto_id"]].append(
                            {
                                "descripcion": linea["descripcion"],
                                "coste": linea["coste"],
                            }
                        )
                    for presupuesto in presupuestos:
                        presupuesto["lineas"] = lineas_por_presupuesto[
                            presupuesto["id"]
                        ]

                reparacion["presupuestos"] = presupuestos
                return reparacion
    except psycopg.Error as error:
        raise error_de_base_de_datos(error) from error


@router.patch(
    "/reparaciones/{reparacion_id}/estado",
    response_model=EstadoEmpleado,
)
def actualizar_estado_reparacion(
    reparacion_id: int,
    cambio: CambioEstado,
    empleado_actual: str = Depends(exigir_empleado),
):
    try:
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE reparaciones
                    SET estado = %s
                    WHERE id = %s
                    RETURNING id;
                    """,
                    (cambio.estado, reparacion_id),
                )
                if cursor.fetchone() is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="La reparación no existe.",
                    )

                return _insertar_evento_estado(
                    cursor,
                    reparacion_id,
                    cambio.estado,
                    cambio.observacion,
                    cambio.compartir_con_cliente,
                    empleado_actual,
                )
    except psycopg.Error as error:
        raise error_de_base_de_datos(error) from error


@router.post(
    "/reparaciones/{reparacion_id}/presupuestos",
    response_model=PresupuestoCreado,
    status_code=status.HTTP_201_CREATED,
)
def crear_presupuesto(
    reparacion_id: int,
    presupuesto: CrearPresupuesto,
    empleado_actual: str = Depends(exigir_empleado),
):
    subtotal, iva, total = _calcular_importes_presupuesto(presupuesto.lineas)
    codigo = secrets.token_urlsafe(24)
    codigo_hash = _codigo_presupuesto_hash(codigo)

    try:
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, matricula, marca, modelo
                    FROM reparaciones
                    WHERE id = %s
                    FOR UPDATE;
                    """,
                    (reparacion_id,),
                )
                reparacion = cursor.fetchone()
                if reparacion is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="La reparación no existe.",
                    )

                cursor.execute(
                    """
                    SELECT id
                    FROM presupuestos
                    WHERE reparacion_id = %s AND estado = 'enviado'
                    LIMIT 1;
                    """,
                    (reparacion_id,),
                )
                if cursor.fetchone() is not None:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Ya existe un presupuesto pendiente de respuesta.",
                    )

                cursor.execute(
                    """
                    SELECT COALESCE(MAX(version), 0) + 1 AS version
                    FROM presupuestos
                    WHERE reparacion_id = %s;
                    """,
                    (reparacion_id,),
                )
                version = cursor.fetchone()["version"]
                cursor.execute(
                    """
                    INSERT INTO presupuestos (
                        reparacion_id,
                        version,
                        estado,
                        subtotal,
                        iva,
                        total,
                        codigo_hash
                    )
                    VALUES (%s, %s, 'enviado', %s, %s, %s, %s)
                    RETURNING
                        id,
                        reparacion_id,
                        version,
                        estado,
                        subtotal,
                        iva,
                        total,
                        fecha_envio,
                        fecha_decision;
                    """,
                    (
                        reparacion_id,
                        version,
                        subtotal,
                        iva,
                        total,
                        codigo_hash,
                    ),
                )
                creado = cursor.fetchone()

                for linea in presupuesto.lineas:
                    cursor.execute(
                        """
                        INSERT INTO presupuesto_lineas (
                            presupuesto_id,
                            descripcion,
                            coste
                        )
                        VALUES (%s, %s, %s);
                        """,
                        (creado["id"], linea.descripcion, linea.coste),
                    )

                cursor.execute(
                    """
                    UPDATE reparaciones
                    SET estado = %s
                    WHERE id = %s;
                    """,
                    (EstadoReparacion.PRESUPUESTO_ENVIADO.value, reparacion_id),
                )
                _insertar_evento_estado(
                    cursor,
                    reparacion_id,
                    EstadoReparacion.PRESUPUESTO_ENVIADO.value,
                    f"Presupuesto {version} enviado al cliente.",
                    True,
                    empleado_actual,
                )

                return {
                    **creado,
                    "matricula": reparacion["matricula"],
                    "marca": reparacion["marca"],
                    "modelo": reparacion["modelo"],
                    "lineas": [
                        {"descripcion": linea.descripcion, "coste": linea.coste}
                        for linea in presupuesto.lineas
                    ],
                    "codigo_acceso": codigo,
                }
    except psycopg.Error as error:
        raise error_de_base_de_datos(error) from error


@router.get(
    "/recepciones",
    response_model=list[RecepcionResumen],
    dependencies=[Depends(exigir_empleado)],
)
def listar_recepciones():
    try:
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, reparacion_id, fecha_recepcion
                    FROM recepciones
                    ORDER BY id DESC;
                    """
                )
                return cursor.fetchall()
    except psycopg.Error as error:
        raise error_de_base_de_datos(error) from error


@router.post(
    "/recepciones",
    response_model=RecepcionRegistrada,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_empleado)],
)
def crear_recepcion(recepcion: RecepcionVehiculo):
    try:
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:

                # Comprobar que existe la reparación
                cursor.execute(
                    """
                    SELECT id
                    FROM reparaciones
                    WHERE id = %s;
                    """,
                    (recepcion.reparacion_id,),
                )

                reparacion = cursor.fetchone()

                if reparacion is None:
                    raise HTTPException(
                        status_code=404,
                        detail="La orden de trabajo no existe."
                    )

                # Guardar la recepción
                cursor.execute(
                    """
                    INSERT INTO recepciones (
                        reparacion_id,
                        kilometros,
                        estado_llegada,
                        motor_arranca,
                        motor_funciona,
                        bateria_marca,
                        bateria_voltaje,
                        nivel_combustible,
                        testigos_encendidos,
                        danos_existentes,
                        observaciones
                    )
                    VALUES (
                        %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s
                    )
                    RETURNING
                        id,
                        reparacion_id,
                        fecha_recepcion,
                        kilometros,
                        estado_llegada,
                        motor_arranca,
                        motor_funciona,
                        bateria_marca,
                        bateria_voltaje,
                        nivel_combustible,
                        testigos_encendidos,
                        danos_existentes,
                        observaciones;
                    """,
                    (
                        recepcion.reparacion_id,
                        recepcion.kilometros,
                        recepcion.estado_llegada,
                        recepcion.motor_arranca,
                        recepcion.motor_funciona,
                        recepcion.bateria_marca,
                        recepcion.bateria_voltaje,
                        recepcion.nivel_combustible,
                        recepcion.testigos_encendidos,
                        recepcion.danos_existentes,
                        recepcion.observaciones,
                    ),
                )

                return cursor.fetchone()

    except psycopg.errors.UniqueViolation as error:
        raise HTTPException(
            status_code=409,
            detail="Esta orden ya tiene una recepción registrada."
        ) from error

    except psycopg.Error as error:
        raise error_de_base_de_datos(error) from error


def _extension_de_foto(contenido: bytes, content_type: str | None) -> str:
    if not contenido:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El archivo de imagen está vacío.",
        )

    firmas = {
        "image/jpeg": (b"\xff\xd8\xff", "jpg"),
        "image/png": (b"\x89PNG\r\n\x1a\n", "png"),
    }

    if content_type == "image/webp":
        if len(contenido) >= 12 and contenido[:4] == b"RIFF" and contenido[8:12] == b"WEBP":
            return "webp"
    elif content_type in firmas:
        firma, extension = firmas[content_type]
        if contenido.startswith(firma):
            return extension

    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="Formato de imagen no válido. Usa JPEG, PNG o WebP.",
    )


def _eliminar_fotos_guardadas(rutas: list[Path]) -> None:
    for ruta in rutas:
        try:
            ruta.unlink(missing_ok=True)
        except OSError:
            logger.exception("No se pudo limpiar el archivo %s tras un error.", ruta)


@router.post(
    "/recepciones/{recepcion_id}/fotografias",
    response_model=list[FotografiaRecepcionRegistrada],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_empleado)],
)
def subir_fotografias_recepcion(
    recepcion_id: int,
    zona: str = Form(...),
    archivos: list[UploadFile] = File(...),
):
    rutas_guardadas: list[Path] = []

    try:
        if recepcion_id <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="El identificador de recepción no es válido.",
            )
        if not archivos:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Selecciona al menos una fotografía.",
            )
        if len(archivos) > MAX_PHOTOS_PER_UPLOAD:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Puedes subir como máximo {MAX_PHOTOS_PER_UPLOAD} fotografías.",
            )

        zona = zona.strip()
        if not zona or len(zona) > 80:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="La zona debe tener entre 1 y 80 caracteres.",
            )

        fotos: list[tuple[bytes, str]] = []
        for archivo in archivos:
            contenido = archivo.file.read(MAX_PHOTO_BYTES + 1)
            if len(contenido) > MAX_PHOTO_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="Cada fotografía debe ocupar como máximo 5 MB.",
                )
            extension = _extension_de_foto(contenido, archivo.content_type)
            fotos.append((contenido, extension))

        resultado: list[dict] = []
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    "SELECT id FROM recepciones WHERE id = %s;",
                    (recepcion_id,),
                )
                if cursor.fetchone() is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="La recepción no existe.",
                    )

                directorio = PHOTO_STORAGE_DIR / str(recepcion_id)
                directorio.mkdir(parents=True, exist_ok=True)
                for contenido, extension in fotos:
                    nombre_archivo = f"{uuid4().hex}.{extension}"
                    ruta = directorio / nombre_archivo
                    ruta.write_bytes(contenido)
                    rutas_guardadas.append(ruta)
                    archivo_relativo = f"{recepcion_id}/{nombre_archivo}"

                    cursor.execute(
                        """
                        INSERT INTO fotografias_recepcion (recepcion_id, zona, archivo)
                        VALUES (%s, %s, %s)
                        RETURNING id, zona, fecha_foto;
                        """,
                        (recepcion_id, zona, archivo_relativo),
                    )
                    foto = cursor.fetchone()
                    resultado.append(
                        {
                            **foto,
                            "url": (
                                f"/api/recepciones/{recepcion_id}/"
                                f"fotografias/{foto['id']}"
                            ),
                        }
                    )

        return resultado
    except HTTPException:
        _eliminar_fotos_guardadas(rutas_guardadas)
        raise
    except psycopg.Error as error:
        _eliminar_fotos_guardadas(rutas_guardadas)
        raise error_de_base_de_datos(error) from error
    except OSError as error:
        _eliminar_fotos_guardadas(rutas_guardadas)
        logger.error("No se pudieron guardar las fotografías.", exc_info=error)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No se pudieron guardar las fotografías.",
        ) from error
    finally:
        for archivo in archivos:
            archivo.file.close()


@router.get(
    "/recepciones/{recepcion_id}/fotografias/{foto_id}",
    dependencies=[Depends(exigir_empleado)],
)
def obtener_fotografia_recepcion(recepcion_id: int, foto_id: int):
    try:
        with conectar_bd() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT archivo
                    FROM fotografias_recepcion
                    WHERE id = %s AND recepcion_id = %s;
                    """,
                    (foto_id, recepcion_id),
                )
                foto = cursor.fetchone()
                if foto is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="La fotografía no existe.",
                    )
    except psycopg.Error as error:
        raise error_de_base_de_datos(error) from error

    directorio = PHOTO_STORAGE_DIR.resolve()
    try:
        ruta = (directorio / foto["archivo"]).resolve()
        ruta.relative_to(directorio)
    except (OSError, ValueError) as error:
        logger.error("La ruta almacenada para una fotografía no es válida.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No se pudo localizar la fotografía.",
        ) from error

    if not ruta.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El archivo de la fotografía no está disponible.",
        )

    media_type = mimetypes.guess_type(ruta.name)[0] or "application/octet-stream"
    return FileResponse(ruta, media_type=media_type, filename=ruta.name)
