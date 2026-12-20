"""Runtime configuration (environment variables; see .env.example)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    supabase_url: str = ""
    # New-style secret key (sb_secret_...) or legacy service_role JWT.
    supabase_service_key: str = Field(
        default="", validation_alias=AliasChoices("SUPABASE_SECRET_KEY", "SUPABASE_SERVICE_ROLE_KEY")
    )
    # Publishable (sb_publishable_...) or legacy anon key — used with user JWTs so RLS applies.
    supabase_anon_key: str = Field(
        default="", validation_alias=AliasChoices("SUPABASE_PUBLISHABLE_KEY", "SUPABASE_ANON_KEY")
    )
    # Only for legacy projects that still sign user JWTs with HS256.
    supabase_jwt_secret: str = ""

    allowed_origins: str = "http://localhost:3000"
    model_dir: Path = Path(__file__).resolve().parents[1] / "models"

    low_confidence: float = 0.60
    demo_daily_cap_per_ip: int = 25
    analyze_daily_cap_per_user: int = 200

    llm_provider: str = "groq"            # groq | gemini | none
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash-lite"
    chat_daily_cap_per_user: int = 30
    chat_daily_cap_global: int = 90      # keep under the provider's free daily request quota
    embed_model: str = "BAAI/bge-small-en-v1.5"

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def supabase_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
