from typing import Annotated, Any

from fastapi import APIRouter, Depends, Form, Request

from app.api.deps import CurrentUser
from app.api.routers import register
from app.dependencies.services import service
from app.services.auth_service import AuthService

router = register(APIRouter(tags=["auth"]))

AuthServiceDep = Annotated[AuthService, Depends(service(AuthService))]


@router.post("/login")
async def login(
    request: Request,
    auth: AuthServiceDep,
    usuario: str = Form(...),
    password: str = Form(...),
) -> dict[str, Any]:
    return await auth.login(
        usuario=usuario,
        password=password,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
        base_url=str(request.base_url),
    )


@router.get("/logout")
async def logout(request: Request, auth: AuthServiceDep) -> dict[str, Any]:
    return await auth.logout(request.headers.get("Authorization", ""))


@router.post("/heartbeat")
async def heartbeat(user: CurrentUser, auth: AuthServiceDep) -> dict[str, Any]:
    return await auth.heartbeat(user.id)


@router.post("/refresh-token")
async def refresh_token(user: CurrentUser, auth: AuthServiceDep) -> dict[str, Any]:
    return auth.refresh(user)
