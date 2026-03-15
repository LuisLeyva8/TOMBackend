"""
app/main.py
Punto de entrada del AI Engine de ServiCore.
FastAPI + CORS + Routers + Health check
"""
import logging
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import inventory_ai, menu_ai, waste_ai, image_ai

# ─── Logging ────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ─── FastAPI App ─────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ─── CORS ────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routers ─────────────────────────────────────────────────────────────────
app.include_router(inventory_ai.router)
app.include_router(menu_ai.router)
app.include_router(waste_ai.router)
app.include_router(image_ai.router)


# ─── Health check ────────────────────────────────────────────────────────────
@app.get("/health", tags=["Sistema"])
async def health():
    """Endpoint para verificar que el servicio está activo."""
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "model": settings.GEMINI_MODEL,
    }


@app.get("/", tags=["Sistema"])
async def root():
    """Bienvenida con resumen de capacidades."""
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "endpoints": {
            "inventory_prediction": "POST /api/ai/predict-inventory",
            "menu_recommendations": "POST /api/ai/menu-recommendations",
            "waste_alerts":         "POST /api/ai/waste-alerts",
            "image_enhancement":    "POST /api/ai/enhance-image",
        },
        "docs": "/docs",
    }


# ─── Entry point ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    logger.info(f"🚀 Iniciando {settings.APP_NAME} en puerto {settings.PORT}")
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        reload=True,
    )
