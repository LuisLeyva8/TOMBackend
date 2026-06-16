from typing import Any

from pydantic import BaseModel, ConfigDict

NEGOCIO_FILLABLE = (
    "nombre",
    "razon_social",
    "rfc",
    "slug",
    "logo",
    "direccion",
    "telefono",
    "email",
    "horario",
    "redes_sociales",
    "tipo_asignacion_mesas",
)


class NegocioUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    nombre: str | None = None
    razon_social: str | None = None
    rfc: str | None = None
    slug: str | None = None
    logo: str | None = None
    direccion: str | None = None
    telefono: str | None = None
    email: str | None = None
    horario: str | None = None
    redes_sociales: Any | None = None
    tipo_asignacion_mesas: str | None = None
    force: Any | None = None

    def datos_enviados(self) -> dict[str, Any]:
        return {
            campo: getattr(self, campo)
            for campo in NEGOCIO_FILLABLE
            if campo in self.model_fields_set
        }

    def force_bool(self) -> bool:
        if isinstance(self.force, bool):
            return self.force
        if isinstance(self.force, (int, float)):
            return self.force == 1
        if isinstance(self.force, str):
            return self.force.strip().lower() in {"1", "true", "on", "yes"}
        return False


class PerfilUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    nombre: str | None = None
    email: str | None = None
    foto_perfil: str | None = None
    password: str | None = None
    tema: str | None = None

    def datos_enviados(self) -> dict[str, Any]:
        return {
            campo: getattr(self, campo)
            for campo in ("nombre", "email", "foto_perfil", "password", "tema")
            if campo in self.model_fields_set
        }
