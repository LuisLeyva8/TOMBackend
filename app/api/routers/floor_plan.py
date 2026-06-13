from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, require_roles
from app.api.routers import register
from app.dependencies.services import service
from app.domain.roles import Rol
from app.schemas.floor_plan import (
    BatchPositionUpdate,
    ObjectCreate,
    ObjectUpdate,
    ZoneCreate,
    ZoneUpdate,
)
from app.services.floor_plan_service import FloorPlanService

router = register(APIRouter(tags=["floor-plan"], dependencies=[Depends(get_current_user)]))

FloorPlanSvc = Annotated[FloorPlanService, Depends(service(FloorPlanService))]
AdminOnly = Depends(require_roles(Rol.ADMIN))


# ── Zones ──────────────────────────────────────────────────────────────────

@router.get("/floor-plan/zones")
async def list_zones(svc: FloorPlanSvc) -> dict[str, Any]:
    return await svc.list_zones()


@router.post("/floor-plan/zones", dependencies=[AdminOnly])
async def create_zone(body: ZoneCreate, svc: FloorPlanSvc) -> dict[str, Any]:
    return await svc.create_zone(body)


@router.put("/floor-plan/zones/{zone_id}", dependencies=[AdminOnly])
async def update_zone(zone_id: int, body: ZoneUpdate, svc: FloorPlanSvc) -> dict[str, Any]:
    return await svc.update_zone(zone_id, body)


@router.delete("/floor-plan/zones/{zone_id}", dependencies=[AdminOnly])
async def delete_zone(zone_id: int, svc: FloorPlanSvc) -> dict[str, Any]:
    return await svc.delete_zone(zone_id)


# ── Objects ────────────────────────────────────────────────────────────────

@router.get("/floor-plan/zones/{zone_id}/objects")
async def list_objects_by_zone(zone_id: int, svc: FloorPlanSvc) -> dict[str, Any]:
    return await svc.list_objects_by_zone(zone_id)


@router.post("/floor-plan/objects", dependencies=[AdminOnly])
async def create_object(body: ObjectCreate, svc: FloorPlanSvc) -> dict[str, Any]:
    return await svc.create_object(body)


# batch-update MUST be defined before {obj_id} to avoid route conflict
@router.put("/floor-plan/objects/batch", dependencies=[AdminOnly])
async def batch_update_positions(body: BatchPositionUpdate, svc: FloorPlanSvc) -> dict[str, Any]:
    return await svc.batch_update_positions(body)


@router.put("/floor-plan/objects/{obj_id}", dependencies=[AdminOnly])
async def update_object(obj_id: int, body: ObjectUpdate, svc: FloorPlanSvc) -> dict[str, Any]:
    return await svc.update_object(obj_id, body)


@router.delete("/floor-plan/objects/{obj_id}", dependencies=[AdminOnly])
async def delete_object(obj_id: int, svc: FloorPlanSvc) -> dict[str, Any]:
    return await svc.delete_object(obj_id)


# ── View ───────────────────────────────────────────────────────────────────

@router.get("/floor-plan/view")
async def get_view(svc: FloorPlanSvc) -> dict[str, Any]:
    return await svc.get_view()


@router.get("/floor-plan/unplaced-mesas", dependencies=[AdminOnly])
async def get_unplaced_mesas(svc: FloorPlanSvc) -> dict[str, Any]:
    return await svc.get_unplaced_mesas()
