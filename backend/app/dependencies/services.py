"""Fábrica genérica de providers: inyecta la sesión en el servicio del módulo.

Uso en routers:
    ServiceDep = Annotated[OrderService, Depends(service(OrderService))]
"""

from collections.abc import Callable
from typing import TypeVar

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import get_db

T = TypeVar("T")


def service(service_class: type[T]) -> Callable[..., T]:
    def provider(session: AsyncSession = Depends(get_db)) -> T:
        return service_class(session)

    return provider
