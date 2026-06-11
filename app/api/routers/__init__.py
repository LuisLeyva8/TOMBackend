"""Registro central de routers. Cada módulo agrega el suyo a ALL_ROUTERS."""

from fastapi import APIRouter

ALL_ROUTERS: list[APIRouter] = []


def register(router: APIRouter) -> APIRouter:
    ALL_ROUTERS.append(router)
    return router
