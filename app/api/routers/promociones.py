import json
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile

from app.api.deps import CurrentUser, get_current_user, require_roles
from app.api.routers import register
from app.dependencies.services import service
from app.domain.roles import Rol
from app.schemas.promociones import ToggleVisibleRequest
from app.services.promociones_service import PromocionesService

router = register(APIRouter(tags=["promociones"], dependencies=[Depends(get_current_user)]))

PromocionesServiceDep = Annotated[PromocionesService, Depends(service(PromocionesService))]
AdminOnly = Depends(require_roles(Rol.ADMIN))


@router.get("/promociones", dependencies=[AdminOnly])
async def index(request: Request, svc: PromocionesServiceDep) -> dict[str, Any]:
    return await svc.index(str(request.base_url))


@router.post("/promociones", dependencies=[AdminOnly])
async def crear(
    request: Request,
    svc: PromocionesServiceDep,
    titulo: str = Form(...),
    descripcion: str | None = Form(None),
    precio_especial: str | None = Form(None),
    dias_semana: str | None = Form(None),
    todo_el_dia: str = Form("true"),
    hora_inicio: str | None = Form(None),
    hora_fin: str | None = Form(None),
    imagen: UploadFile | None = File(None),
    imagen_ai: UploadFile | None = File(None),
) -> dict[str, Any]:
    imagen_bytes = await imagen.read() if imagen and imagen.filename else None
    imagen_ext = imagen.filename.rsplit(".", 1)[-1].lower() if imagen_bytes else None
    imagen_ai_bytes = await imagen_ai.read() if imagen_ai and imagen_ai.filename else None
    imagen_ai_ext = imagen_ai.filename.rsplit(".", 1)[-1].lower() if imagen_ai_bytes else None

    dias = json.loads(dias_semana) if dias_semana else None
    es_todo_el_dia = todo_el_dia.lower() not in ("false", "0")
    precio = Decimal(precio_especial) if precio_especial else None

    return await svc.crear(
        base_url=str(request.base_url),
        titulo=titulo,
        descripcion=descripcion,
        precio_especial=precio,
        imagen_bytes=imagen_bytes,
        imagen_ext=imagen_ext,
        imagen_ai_bytes=imagen_ai_bytes,
        imagen_ai_ext=imagen_ai_ext,
        dias_semana=dias,
        todo_el_dia=es_todo_el_dia,
        hora_inicio=hora_inicio,
        hora_fin=hora_fin,
    )


@router.post("/promociones/{promo_id}", dependencies=[AdminOnly])
async def actualizar(
    promo_id: int,
    request: Request,
    svc: PromocionesServiceDep,
    titulo: str = Form(...),
    descripcion: str | None = Form(None),
    precio_especial: str | None = Form(None),
    dias_semana: str | None = Form(None),
    todo_el_dia: str = Form("true"),
    hora_inicio: str | None = Form(None),
    hora_fin: str | None = Form(None),
    imagen: UploadFile | None = File(None),
    imagen_ai: UploadFile | None = File(None),
) -> dict[str, Any]:
    imagen_bytes = await imagen.read() if imagen and imagen.filename else None
    imagen_ext = imagen.filename.rsplit(".", 1)[-1].lower() if imagen_bytes else None
    imagen_ai_bytes = await imagen_ai.read() if imagen_ai and imagen_ai.filename else None
    imagen_ai_ext = imagen_ai.filename.rsplit(".", 1)[-1].lower() if imagen_ai_bytes else None

    dias = json.loads(dias_semana) if dias_semana else None
    es_todo_el_dia = todo_el_dia.lower() not in ("false", "0")
    precio = Decimal(precio_especial) if precio_especial else None

    return await svc.actualizar(
        promo_id=promo_id,
        base_url=str(request.base_url),
        titulo=titulo,
        descripcion=descripcion,
        precio_especial=precio,
        imagen_bytes=imagen_bytes,
        imagen_ext=imagen_ext,
        imagen_ai_bytes=imagen_ai_bytes,
        imagen_ai_ext=imagen_ai_ext,
        dias_semana=dias,
        todo_el_dia=es_todo_el_dia,
        hora_inicio=hora_inicio,
        hora_fin=hora_fin,
    )


@router.post("/promociones/{promo_id}/aprobar", dependencies=[AdminOnly])
async def aprobar(promo_id: int, svc: PromocionesServiceDep) -> dict[str, Any]:
    return await svc.aprobar(promo_id)


@router.post("/promociones/{promo_id}/toggle-visible", dependencies=[AdminOnly])
async def toggle_visible(
    promo_id: int,
    body: ToggleVisibleRequest,
    svc: PromocionesServiceDep,
) -> dict[str, Any]:
    return await svc.toggle_visible(promo_id, body.visible)


@router.delete("/promociones/{promo_id}", dependencies=[AdminOnly])
async def eliminar(promo_id: int, svc: PromocionesServiceDep) -> dict[str, Any]:
    return await svc.eliminar(promo_id)


@router.get("/mesero/promociones")
async def mesero_index(request: Request, svc: PromocionesServiceDep) -> dict[str, Any]:
    return await svc.mesero_index(str(request.base_url))
