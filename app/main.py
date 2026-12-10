import secrets

from fastapi import FastAPI

from . import auth, citas, database, facturas, recepcion
from .autenticacion import (
    cerrar_sesion_empleado,
    iniciar_sesion_empleado,
    registrar_empleado,
    router as auth_router,
    verificar_sesion_empleado,
)
from .database import (
    conectar_bd,
    error_de_base_de_datos,
    insertar_evento_estado,
)
from .citas import (
    gestionar_cita,
    listar_citas,
    router as citas_router,
    solicitar_cita,
)
from .facturas import (
    _calcular_lineas_factura,
    crear_factura,
    listar_facturas_reparacion,
    router as facturas_router,
)
from .models import (
    CambioEstado,
    CambioEstadoCita,
    CitaRegistrada,
    ConsultaReparacionCliente,
    ConsultarPresupuestoCliente,
    CredencialesEmpleado,
    CrearFactura,
    CrearPresupuesto,
    DecidirPresupuestoCliente,
    DocumentoCliente,
    EmpleadoRegistrado,
    EstadoCliente,
    EstadoEmpleado,
    EstadoReparacion,
    FacturaLineaEntrada,
    FacturaLineaRegistrada,
    FacturaRegistrada,
    FotografiaRecepcionRegistrada,
    LineaPresupuesto,
    LineaPresupuestoEntrada,
    NuevaReparacion,
    PresupuestoCliente,
    PresupuestoCreado,
    PresupuestoEmpleado,
    RecepcionRegistrada,
    RecepcionResumen,
    RecepcionVehiculo,
    RegistroEmpleado,
    Reparacion,
    ReparacionCreada,
    ReparacionConsultable,
    SeguimientoReparacionEmpleado,
    SolicitudCita,
)
from .presupuesto import (
    _calcular_importes_presupuesto,
    _codigo_presupuesto_hash,
    _decodificar_firma_png,
    _cargar_presupuesto_cliente,
    consultar_presupuesto_cliente,
    decidir_presupuesto_cliente,
    obtener_firma_presupuesto,
    regenerar_codigo_presupuesto,
    router as presupuestos_router,
)
from .recepcion import (
    MAX_PHOTOS_PER_UPLOAD,
    MAX_PHOTO_BYTES,
    PHOTO_STORAGE_DIR,
    _eliminar_fotos_guardadas,
    _extension_de_foto,
    actualizar_estado_reparacion,
    crear_presupuesto,
    crear_recepcion,
    listar_recepciones,
    listar_reparaciones,
    obtener_fotografia_recepcion,
    obtener_seguimiento_reparacion,
    router as recepciones_router,
    subir_fotografias_recepcion,
)
from .reparaciones import (
    consultar_reparaciones,
    crear_reparacion,
    crear_registro,
    regenerar_codigo_acceso_cliente,
    router as reparaciones_router,
    total_pendientes,
    total_registro,
)


_autenticacion_configurada = auth._autenticacion_configurada
_crear_sesion_empleado = auth._crear_sesion_empleado
_decodificar_url_segura = auth._decodificar_url_segura
_hash_password = auth._hash_password
_sesion_empleado_valida = auth._sesion_empleado_valida
_usuario_de_sesion = auth._usuario_de_sesion
_validar_credenciales_empleado = auth._validar_credenciales_empleado
exigir_empleado = auth.exigir_empleado
PASSWORD_HASH_ITERATIONS = auth.PASSWORD_HASH_ITERATIONS
SECURE_COOKIES = auth.SECURE_COOKIES
SESSION_COOKIE_NAME = auth.SESSION_COOKIE_NAME
SESSION_LIFETIME_SECONDS = auth.SESSION_LIFETIME_SECONDS
SESSION_SECRET = auth.SESSION_SECRET
STAFF_PASSWORD = auth.STAFF_PASSWORD
STAFF_USERNAME = auth.STAFF_USERNAME

app = FastAPI(title="API de reparaciones", version="1.0.0")
app.include_router(auth_router)
app.include_router(reparaciones_router)
app.include_router(recepciones_router)
app.include_router(presupuestos_router)
app.include_router(citas_router)
app.include_router(facturas_router)
