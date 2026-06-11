from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, get_current_user
from app.api.routers import register
from app.dependencies.services import service
from app.services.suggestions_service import SuggestionsService

router = register(APIRouter(tags=["suggestions"], dependencies=[Depends(get_current_user)]))

SuggestionsServiceDep = Annotated[SuggestionsService, Depends(service(SuggestionsService))]


@router.get("/suggestions")
async def index(svc: SuggestionsServiceDep) -> dict[str, Any]:
    return await svc.index()


@router.post("/suggestions")
async def store(
    request: Request,
    user: CurrentUser,
    svc: SuggestionsServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    return await svc.store(
        nombre=body.get("nombre", ""),
        precio=Decimal(str(body.get("precio", "0"))),
        categoria=body.get("categoria", ""),
        descripcion=body.get("descripcion"),
        imagen=body.get("imagen"),
        chef_id=user.id,
    )


@router.post("/suggestions/{suggestion_id}/accept")
async def accept(suggestion_id: int, svc: SuggestionsServiceDep) -> dict[str, Any]:
    return await svc.accept(suggestion_id)


@router.post("/suggestions/{suggestion_id}/reject")
async def reject(suggestion_id: int, svc: SuggestionsServiceDep) -> dict[str, Any]:
    return await svc.reject(suggestion_id)
