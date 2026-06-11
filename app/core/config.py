from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "TOM"
    app_env: str = "local"
    app_debug: bool = False

    database_url: str = "mysql+aiomysql://pos_user:pos2024@db:3306/pos_restaurante?charset=utf8mb4"

    jwt_secret: str = "TOM_SecretKey2026!"
    jwt_ttl_hours: int = 8

    cors_allowed_origins: str = "http://localhost:4200"
    timezone: str = "America/Mexico_City"

    storage_path: str = "storage"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    image_gen_model: str = "gemini-2.0-flash-preview-image-generation"

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
