import importlib
import pkgutil
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.errors import register_exception_handlers


def _load_routers() -> None:
    import app.api.routers as routers_pkg

    for module_info in pkgutil.iter_modules(routers_pkg.__path__):
        importlib.import_module(f"app.api.routers.{module_info.name}")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="TOM Backend",
        version="2.0.0",
        docs_url="/docs" if settings.app_debug else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    _load_routers()
    from app.api.routers import ALL_ROUTERS

    for router in ALL_ROUTERS:
        app.include_router(router, prefix="/api")

    storage = Path(settings.storage_path)
    if storage.is_dir():
        app.mount("/storage", StaticFiles(directory=storage), name="storage")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "TOM Backend", "version": "2.0.0"}

    return app


app = create_app()
