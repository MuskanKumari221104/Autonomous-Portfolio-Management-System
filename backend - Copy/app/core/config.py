"""Application settings loaded from environment variables."""

from __future__ import annotations

import os
import secrets
from functools import lru_cache
from typing import List


class Settings:
    """Runtime settings for APMS backend."""

    def __init__(self) -> None:
        self.APP_NAME: str = os.getenv("APP_NAME", "Autonomous Portfolio Management System")
        self.ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
        self.DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./apms.db")
        self.JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY") or (
            "dev-only-ephemeral-secret-override-in-prod"
            if self.ENVIRONMENT == "development"
            else secrets.token_urlsafe(32)
        )
        self.JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
        self.ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
        raw_cors = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        )
        self.CORS_ORIGINS: List[str] = [o.strip() for o in raw_cors.split(",") if o.strip()]
        self.RISK_FREE_RATE: float = float(os.getenv("RISK_FREE_RATE", "0.0425"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
