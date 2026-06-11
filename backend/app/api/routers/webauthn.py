from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, get_current_user
from app.api.routers import register
from app.dependencies.services import service
from app.schemas.webauthn import (
    LoginConfirmRequest,
    LoginOptionsRequest,
    RegisterConfirmRequest,
    RegisterOptionsRequest,
)
from app.services.webauthn_service import WebauthnService

router = register(APIRouter(tags=["webauthn"]))

WebauthnServiceDep = Annotated[WebauthnService, Depends(service(WebauthnService))]


@router.post("/webauthn/register-options", dependencies=[Depends(get_current_user)])
async def register_options(
    body: RegisterOptionsRequest,
    request: Request,
    svc: WebauthnServiceDep,
) -> dict[str, Any]:
    return await svc.register_options(body.usuario_id, str(request.base_url))


@router.post("/webauthn/register-confirm", dependencies=[Depends(get_current_user)])
async def register_confirm(
    body: RegisterConfirmRequest,
    svc: WebauthnServiceDep,
) -> dict[str, Any]:
    return await svc.register_confirm(body.usuario_id, body.attestation, body.nickname)


@router.post("/webauthn/login-options")
async def login_options(
    body: LoginOptionsRequest,
    request: Request,
    svc: WebauthnServiceDep,
) -> dict[str, Any]:
    return await svc.login_options(body.usuario, body.credential_id, str(request.base_url))


@router.post("/webauthn/login-confirm")
async def login_confirm(
    body: LoginConfirmRequest,
    request: Request,
    svc: WebauthnServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    return await svc.login_confirm(body.usuario, body.assertion, ip, user_agent)
