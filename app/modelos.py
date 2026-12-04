"""Validación de entrada (primera barrera; la BD vuelve a validar con CHECK y FK)."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, field_validator, model_validator

Texto = lambda maximo: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=maximo)]  # noqa: E731
Rol = Literal["administracion", "coordinacion", "ventas", "diseno", "operacion"]
Identificador = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=40,
                                                 pattern=r"^[A-Za-z0-9._-]+$")]
# Normaliza a mayúsculas ANTES de validar el patrón (StringConstraints valida el patrón primero).
_mayus = BeforeValidator(lambda v: v.strip().upper() if isinstance(v, str) else v)
Password = Annotated[str, StringConstraints(min_length=10, max_length=128)]


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Estricto):
    identificador: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class CambioPassword(Estricto):
    actual: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    nueva: Password


class LineaNueva(Estricto):
    producto: Texto(120)
    cantidad: int = Field(gt=0, le=100000)
    especificaciones: dict[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)],
                           Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]] = Field(
        default_factory=dict, max_length=20)


class FormaAvance(Estricto):
    """Cómo empieza una etapa respecto de la anterior (por omisión, cuando la anterior termina)."""
    en_paralelo: bool = False        # junto con la anterior
    traspaso_parcial: bool = False   # con las primeras unidades buenas de la anterior

    @model_validator(mode="after")
    def _una_forma(self):
        if self.en_paralelo and self.traspaso_parcial:
            raise ValueError("Una etapa va en paralelo o con traspaso parcial, no ambas")
        return self


class EtapaNueva(FormaAvance):
    actividad: Texto(120)
    area_id: int = Field(gt=0)
    responsable_id: int | None = Field(default=None, gt=0)


class EtapaModelo(FormaAvance):
    actividad: Texto(120)
    area_id: int = Field(gt=0)


Codigo = Annotated[str, _mayus, StringConstraints(min_length=2, max_length=20, pattern=r"^[A-Z0-9_]+$")]


class TipoTrabajoNuevo(Estricto):
    codigo: Codigo
    nombre: Texto(60)
    requiere_diseno: bool = True
    etapas: list[EtapaModelo] = Field(min_length=1, max_length=20)


class TipoTrabajoCambio(Estricto):
    nombre: Texto(60) | None = None
    requiere_diseno: bool | None = None
    activo: bool | None = None
    etapas: list[EtapaModelo] | None = Field(default=None, min_length=1, max_length=20)


Prioridad = Literal["normal", "urgente"]
CategoriaDetencion = Literal["insumos", "maquina", "diseno", "personal", "calidad", "otro"]


class MaterialNuevo(Estricto):
    descripcion: Texto(120)
    cantidad: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None = None
    etapa_id: int | None = Field(default=None, gt=0)
    disponible: bool = False


class MaterialCambio(Estricto):
    disponible: bool


class OrdenNueva(Estricto):
    codigo: Annotated[str, _mayus, StringConstraints(min_length=2, max_length=30, pattern=r"^[A-Z0-9][A-Z0-9-]*$")]
    cliente: Texto(120) | None = None
    descripcion: Texto(500)
    fecha_compromiso: date | None = None
    tipo_trabajo_id: int | None = Field(default=None, gt=0)
    requiere_diseno: bool | None = None
    prioridad: Prioridad = "normal"
    lineas: list[LineaNueva] = Field(min_length=1, max_length=30)
    materiales: list[MaterialNuevo] = Field(default_factory=list, max_length=30)

    @field_validator("fecha_compromiso")
    @classmethod
    def _fecha_razonable(cls, v: date | None) -> date | None:
        if v is not None and not (2020 <= v.year <= 2100):
            raise ValueError("Fecha fuera de rango")
        return v


class OrdenCambio(Estricto):
    cliente: Texto(120) | None = None
    descripcion: Texto(500) | None = None
    fecha_compromiso: date | None = None
    prioridad: Prioridad | None = None


class LineaCambio(Estricto):
    producto: Texto(120) | None = None
    cantidad: int | None = Field(default=None, gt=0, le=100000)
    especificaciones: dict[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)],
                           Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]] | None = Field(
        default=None, max_length=20)


class Cierre(Estricto):
    cierre: Literal["entregada", "anulada"]
    motivo: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None

    @model_validator(mode="after")
    def _anulacion_con_motivo(self):
        if self.cierre == "anulada" and not self.motivo:
            raise ValueError("La anulación requiere un motivo")
        return self


class NotaNueva(Estricto):
    texto: Texto(500)


class Movimiento(Estricto):
    direccion: Literal["subir", "bajar"]


class EtapaCambio(Estricto):
    actividad: Texto(120) | None = None
    area_id: int | None = Field(default=None, gt=0)
    responsable_id: int | None = Field(default=None, gt=0)
    quitar_responsable: bool = False
    en_paralelo: bool | None = None
    traspaso_parcial: bool | None = None

    @model_validator(mode="after")
    def _una_forma(self):
        if self.en_paralelo and self.traspaso_parcial:
            raise ValueError("Una etapa va en paralelo o con traspaso parcial, no ambas")
        return self


class Transicion(Estricto):
    estado: Literal["en_proceso", "pausada", "completada"]
    motivo: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None
    categoria: CategoriaDetencion | None = None

    @model_validator(mode="after")
    def _pausa_con_motivo(self):
        # También lo exige la BD; aquí se responde antes y con un error de validación claro.
        if self.estado == "pausada" and not self.motivo:
            raise ValueError("La pausa requiere un motivo")
        if self.estado != "pausada" and self.categoria:
            raise ValueError("La categoría solo aplica a una detención")
        return self


class ProduccionNueva(Estricto):
    buenas: int = Field(default=0, ge=0, le=100000)
    merma: int = Field(default=0, ge=0, le=100000)
    nota: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None

    @model_validator(mode="after")
    def _coherente(self):
        if self.buenas + self.merma == 0:
            raise ValueError("Indica unidades buenas o merma")
        if self.merma > 0 and not self.nota:
            raise ValueError("La merma requiere una explicación")
        return self


class DisenoNuevo(Estricto):
    descripcion: Texto(500)
    referencia: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None


class Revision(Estricto):
    decision: Literal["aprobado", "rechazado"]
    observaciones: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class UsuarioNuevo(Estricto):
    identificador: Identificador
    nombre: Texto(80)
    rol: Rol
    area_id: int | None = Field(default=None, gt=0)
    password: Password


class UsuarioCambio(Estricto):
    nombre: Texto(80) | None = None
    rol: Rol | None = None
    area_id: int | None = Field(default=None, gt=0)
    quitar_area: bool = False
    activo: bool | None = None
    password: Password | None = None


class AreaNueva(Estricto):
    codigo: Codigo
    nombre: Texto(60)


class AreaCambio(Estricto):
    nombre: Texto(60) | None = None
    activa: bool | None = None
