from typing import Any

from pydantic import BaseModel


class RegisterOptionsRequest(BaseModel):
    usuario_id: int


class RegisterConfirmRequest(BaseModel):
    usuario_id: int
    attestation: dict[str, Any] | None = None
    nickname: str | None = None


class LoginOptionsRequest(BaseModel):
    usuario: str | None = None
    credential_id: str | None = None


class LoginConfirmRequest(BaseModel):
    usuario: str | None = None
    assertion: dict[str, Any] | None = None
