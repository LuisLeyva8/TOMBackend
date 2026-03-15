import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    IMAGEN_MODEL: str = os.getenv("IMAGE_GEN_MODEL", "gemini-2.0-flash-preview-image-generation")
    PORT: int = int(os.getenv("PORT", "8001"))
    ALLOWED_ORIGINS: list[str] = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:4200"
    ).split(",")

    APP_NAME: str = "ServiCore AI Engine"
    APP_VERSION: str = "1.0.0"
    APP_DESCRIPTION: str = (
        "Microservicio de Inteligencia Artificial para restaurantes. "
        "Potenciado por Google Gemini."
    )

settings = Settings()
