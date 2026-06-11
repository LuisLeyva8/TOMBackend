from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, get_current_user, require_roles
from app.api.routers import register
from app.core.ratelimit import throttle
from app.dependencies.services import service
from app.domain.roles import Rol
from app.services.customer_requests_service import CustomerRequestsService

router = register(APIRouter(tags=["customer_requests"]))

CRServiceDep = Annotated[CustomerRequestsService, Depends(service(CustomerRequestsService))]
AdminOnly = Depends(require_roles(Rol.ADMIN))


# ── Public routes (no auth required) ─────────────────────────────────────────

@router.get("/public/info/{token}")
async def get_public_table_info(token: str, svc: CRServiceDep) -> dict[str, Any]:
    result = await svc.get_public_table_info(token)
    if result is None:
        return {"error": True, "message": "Token inválido"}
    return result


@router.post(
    "/public/request/{token}",
    dependencies=[Depends(throttle("public-request", 10, 60))],
)
async def public_store(
    token: str,
    request: Request,
    svc: CRServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    result = await svc.public_store(
        token=token,
        request_type=body.get("request_type", ""),
        message=body.get("message"),
        table_id=body.get("table_id"),
    )
    result.pop("status_code", None)
    return result


# ── Mesero routes ─────────────────────────────────────────────────────────────

@router.get("/mesero/requests", dependencies=[Depends(get_current_user)])
async def index(user: CurrentUser, svc: CRServiceDep) -> list[dict[str, Any]]:
    return await svc.index(user.id)


@router.patch(
    "/mesero/requests/{request_id}",
    dependencies=[Depends(get_current_user)],
)
async def update_status(
    request_id: int,
    request: Request,
    user: CurrentUser,
    svc: CRServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    result = await svc.update_status(request_id, user.id, body.get("status", ""))
    result.pop("status_code", None)
    return result


@router.get(
    "/mesero/mesas/{mesa_id}/qr",
    dependencies=[Depends(get_current_user)],
)
async def get_table_qr_image(
    mesa_id: int,
    request: Request,
    svc: CRServiceDep,
) -> dict[str, Any]:
    return await svc.get_table_qr_image(mesa_id, str(request.base_url))


@router.post(
    "/mesero/mesas/{mesa_id}/generar-qr",
    dependencies=[Depends(require_roles(Rol.ADMIN, Rol.MESERO, Rol.CAJERO))],
)
async def generate_table_qr_mesero(mesa_id: int, svc: CRServiceDep) -> dict[str, Any]:
    return await svc.generate_table_qr_token(mesa_id)


# ── Admin routes ──────────────────────────────────────────────────────────────

@router.post("/admin/usuario/{user_id}/qr-token", dependencies=[AdminOnly])
async def generate_user_qr_token(user_id: int, svc: CRServiceDep) -> dict[str, Any]:
    return await svc.generate_user_qr_token(user_id)


@router.post("/admin/mesa/{mesa_id}/qr-token", dependencies=[AdminOnly])
async def generate_table_qr_token(mesa_id: int, svc: CRServiceDep) -> dict[str, Any]:
    return await svc.generate_table_qr_token(mesa_id)


@router.delete("/admin/mesa/{mesa_id}/qr-token", dependencies=[AdminOnly])
async def clear_table_qr_token(mesa_id: int, svc: CRServiceDep) -> dict[str, Any]:
    return await svc.clear_table_qr_token(mesa_id)
