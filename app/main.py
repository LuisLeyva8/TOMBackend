import importlib
import logging
import pkgutil


from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


from app.core.config import get_settings
from app.core.errors import register_exception_handlers

_log = logging.getLogger(__name__)


def _load_routers() -> None:
    import app.api.routers as routers_pkg

    for module_info in pkgutil.iter_modules(routers_pkg.__path__):
        try:
            importlib.import_module(f"app.api.routers.{module_info.name}")
        except Exception as exc:
            _log.warning("No se pudo cargar el router %s: %s", module_info.name, exc)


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

    # Load routers if they haven't been loaded yet
    import app.api.routers as routers_module
    if not routers_module.ALL_ROUTERS:
        _load_routers()

    for router in routers_module.ALL_ROUTERS:
        app.include_router(router, prefix="/api")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "TOM Backend", "version": "2.0.0"}

    return app


app = create_app()
