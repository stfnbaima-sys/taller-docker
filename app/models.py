from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
)

DOCUMENTO_PATTERN = r"^([0-9]{8}[A-ZÑ]|[A-ZÑ][0-9]{7}[A-ZÑ])$"


class DocumentoCliente(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    dni: str = Field(
        min_length=9,
        max_length=9,
        pattern=DOCUMENTO_PATTERN
    )

    @field_validator("dni", mode="before")
    @classmethod
    def normalizar_dni(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

class NuevaReparacion(DocumentoCliente):
    matricula: str = Field(min_length=1, max_length=20)
    marca: str = Field(min_length=1, max_length=50)
    modelo: str = Field(min_length=1, max_length=50)
    anio: int = Field(gt=0)
    cliente: str = Field(min_length=1, max_length=100)
    telefono: str = Field(min_length=1, max_length=20)
    averia: str = Field(min_length=1)


class Reparacion(BaseModel):
    id: int
    matricula: str
    marca: str
    modelo: str
    anio: int
    cliente: str
    telefono: str
    averia: str
    fecha_entrada: date
    fecha_salida: date | None
    coste: Decimal | None
    estado: str


class ReparacionCreada(Reparacion):
    codigo_acceso_cliente: str


class EstadoCliente(BaseModel):
    estado: str
    fecha: datetime
    observacion: str | None


class ReparacionConsultable(BaseModel):
    id: int
    matricula: str
    marca: str
    modelo: str
    anio: int
    fecha_entrada: date
    fecha_salida: date | None
    estado: str
    historial: list[EstadoCliente]
    presupuesto_disponible: bool
    presupuesto_estado: str | None


class ConsultaReparacionCliente(DocumentoCliente):
    codigo_acceso: str = Field(
        min_length=32,
        max_length=32,
        pattern=r"^[A-Za-z0-9_-]{32}$",
    )


class EstadoReparacion(str, Enum):
    PENDIENTE = "Pendiente"
    DIAGNOSTICO = "En diagnóstico"
    PRESUPUESTO_ENVIADO = "Presupuesto enviado"
    PRESUPUESTO_ACEPTADO = "Presupuesto aceptado"
    PRESUPUESTO_RECHAZADO = "Presupuesto rechazado"
    EN_REPARACION = "En reparación"
    FINALIZADO = "Finalizado"
    ENTREGADO = "Entregado"


ESTADOS_EDITABLES_EMPLEADO = {
    EstadoReparacion.PENDIENTE.value,
    EstadoReparacion.DIAGNOSTICO.value,
    EstadoReparacion.PRESUPUESTO_ENVIADO.value,
    EstadoReparacion.EN_REPARACION.value,
    EstadoReparacion.FINALIZADO.value,
    EstadoReparacion.ENTREGADO.value,
}


class EstadoEmpleado(EstadoCliente):
    visible_cliente: bool
    empleado_usuario: str | None


class CambioEstado(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: str
    observacion: str | None = Field(default=None, max_length=2000)
    compartir_con_cliente: bool = False

    @field_validator("estado")
    @classmethod
    def validar_estado(cls, value: str) -> str:
        if value not in ESTADOS_EDITABLES_EMPLEADO:
            raise ValueError("El estado seleccionado no es editable por el empleado.")
        return value

    @field_validator("observacion", mode="before")
    @classmethod
    def normalizar_observacion(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value


class LineaPresupuestoEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    descripcion: str = Field(min_length=1, max_length=200)
    coste: Decimal = Field(gt=0, max_digits=10, decimal_places=2)

    @field_validator("descripcion", mode="before")
    @classmethod
    def normalizar_descripcion(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class CrearPresupuesto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lineas: list[LineaPresupuestoEntrada] = Field(min_length=1, max_length=50)


class ConsultarPresupuestoCliente(DocumentoCliente):
    codigo: str = Field(min_length=32, max_length=32, pattern=r"^[A-Za-z0-9_-]{32}$")


class DecidirPresupuestoCliente(ConsultarPresupuestoCliente):
    decision: str = Field(pattern=r"^(aceptado|rechazado)$")
    firma_png: str = Field(min_length=40, max_length=300_000)


class LineaPresupuesto(BaseModel):
    descripcion: str
    coste: Decimal


class PresupuestoCliente(BaseModel):
    id: int
    reparacion_id: int
    version: int
    estado: str
    matricula: str
    marca: str
    modelo: str
    lineas: list[LineaPresupuesto]
    subtotal: Decimal
    iva: Decimal
    total: Decimal
    fecha_envio: datetime
    fecha_decision: datetime | None


class PresupuestoCreado(PresupuestoCliente):
    codigo_acceso: str


class PresupuestoEmpleado(BaseModel):
    id: int
    version: int
    estado: str
    lineas: list[LineaPresupuesto]
    subtotal: Decimal
    iva: Decimal
    total: Decimal
    fecha_envio: datetime
    fecha_decision: datetime | None
    firma_disponible: bool


class SeguimientoReparacionEmpleado(BaseModel):
    id: int
    matricula: str
    marca: str
    modelo: str
    anio: int
    estado: str
    historial: list[EstadoEmpleado]
    presupuestos: list[PresupuestoEmpleado]
    cliente: str | None = None
    dni: str | None = None


class RecepcionVehiculo(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reparacion_id: int = Field(gt=0)
    kilometros: int = Field(ge=0)
    estado_llegada: str = Field(min_length=1, max_length=30)
    motor_arranca: bool
    motor_funciona: bool
    bateria_marca: str | None = Field(default=None, max_length=80)
    bateria_voltaje: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=5,
        decimal_places=2,
    )
    nivel_combustible: str | None = Field(default=None, max_length=30)
    testigos_encendidos: str | None = None
    danos_existentes: str | None = None
    observaciones: str | None = None


class RecepcionRegistrada(BaseModel):
    id: int
    reparacion_id: int
    fecha_recepcion: datetime
    kilometros: int
    estado_llegada: str
    motor_arranca: bool
    motor_funciona: bool
    bateria_marca: str | None
    bateria_voltaje: Decimal | None
    nivel_combustible: str | None
    testigos_encendidos: str | None
    danos_existentes: str | None
    observaciones: str | None


class RecepcionResumen(BaseModel):
    id: int
    reparacion_id: int
    fecha_recepcion: datetime


class FotografiaRecepcionRegistrada(BaseModel):
    id: int
    zona: str
    fecha_foto: datetime
    url: str


class CredencialesEmpleado(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-z0-9._-]+$",
    )
    password: SecretStr = Field(min_length=1, max_length=256)

    @field_validator("username", mode="before")
    @classmethod
    def normalizar_usuario(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class RegistroEmpleado(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str = Field(min_length=1, max_length=100)
    usuario: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-z0-9._-]+$",
    )
    password: SecretStr = Field(min_length=12, max_length=128)

    @field_validator("nombre", mode="before")
    @classmethod
    def normalizar_nombre(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("usuario", mode="before")
    @classmethod
    def normalizar_usuario(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class EmpleadoRegistrado(BaseModel):
    id: int
    nombre: str
    usuario: str
    fecha_registro: datetime


class SolicitudCita(DocumentoCliente):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    nombre: str = Field(min_length=1, max_length=100)
    telefono: str = Field(min_length=6, max_length=20)
    matricula: str = Field(min_length=1, max_length=20)
    marca: str = Field(min_length=1, max_length=50)
    modelo: str = Field(min_length=1, max_length=50)
    fecha: date
    hora: time
    motivo: str = Field(min_length=1, max_length=1000)

    @field_validator("fecha")
    @classmethod
    def validar_fecha_futura(cls, value: date) -> date:
        if value <= date.today():
            raise ValueError("La fecha de la cita debe ser posterior a hoy.")
        return value


class CitaRegistrada(BaseModel):
    id: int
    nombre: str
    dni: str
    telefono: str
    matricula: str
    marca: str
    modelo: str
    fecha: date
    hora: time
    motivo: str
    estado: str
    creada_en: datetime


class CambioEstadoCita(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: Literal["confirmada", "rechazada"]


class FacturaLineaEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    tipo: Literal["mano_obra", "material"]
    descripcion: str = Field(min_length=1, max_length=200)
    cantidad: Decimal = Field(gt=0, max_digits=8, decimal_places=2)
    precio_unitario: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    iva_porcentaje: Decimal = Field(
        default=Decimal("21.00"),
        ge=0,
        le=100,
        max_digits=5,
        decimal_places=2,
    )


class CrearFactura(DocumentoCliente):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    cliente: str = Field(min_length=1, max_length=100)
    direccion_facturacion: str = Field(min_length=3, max_length=250)
    lineas: list[FacturaLineaEntrada] = Field(min_length=1, max_length=50)


class FacturaLineaRegistrada(BaseModel):
    tipo: Literal["mano_obra", "material"]
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    iva_porcentaje: Decimal
    subtotal: Decimal
    iva: Decimal
    total: Decimal


class FacturaRegistrada(BaseModel):
    id: int
    numero: str
    reparacion_id: int
    cliente: str
    dni: str
    direccion_facturacion: str
    emisor_nombre: str
    emisor_nif: str
    emisor_direccion: str
    subtotal: Decimal
    iva: Decimal
    total: Decimal
    fecha_emision: datetime
    emitida_por: str
    lineas: list[FacturaLineaRegistrada]
    