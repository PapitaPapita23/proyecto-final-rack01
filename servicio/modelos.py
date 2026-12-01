"""Contratos de datos compartidos por el sensor, el bot, el chatbot y el agente."""
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
EquipoId = Annotated[str, StringConstraints(pattern=r"^RACK-\d{2}$")]


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Lectura(Estricto):
    lectura_id: Texto
    equipo_id: EquipoId
    temperatura_c: float = Field(ge=-40, le=125, allow_inf_nan=False)
    fecha_hora: AwareDatetime


class Ficha(Estricto):
    equipo_id: EquipoId
    ubicacion: Texto
    cola_atencion: Texto


class Propuesta(Estricto):
    """JSON que prepara la IA, con los cuatro campos que pide la guia."""
    equipo_id: EquipoId
    temperatura_c: float = Field(allow_inf_nan=False)
    resumen: Texto
    cola_atencion: Texto = Field(alias="cola_atención")


class Decision(Estricto):
    aprobador: Texto
    decision: Literal["aprobar", "rechazar"]


class Excepcion(Estricto):
    incidente_id: Texto | None = None
    equipo_id: Texto | None = None
    origen: Literal["rpa", "agente", "ia"]
    motivo: Texto
