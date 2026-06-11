from typing import Any


class DomainError(Exception):
    """Error de negocio. `body` permite paridad exacta con respuestas Laravel
    que no siguen el formato estándar {"error": true, "mensaje": ...}."""

    status_code = 400

    def __init__(
        self,
        mensaje: str,
        status_code: int | None = None,
        body: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        if status_code is not None:
            self.status_code = status_code
        self.body = body


class NotFoundError(DomainError):
    status_code = 404


class BusinessRuleError(DomainError):
    status_code = 400


class UnauthorizedError(DomainError):
    status_code = 401


class ForbiddenError(DomainError):
    status_code = 403


class ConflictError(DomainError):
    status_code = 409
