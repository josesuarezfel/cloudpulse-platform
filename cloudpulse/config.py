"""Environment-driven configuration for CloudPulse Platform."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"


@dataclass(frozen=True)
class AppConfig:
    host: str = "0.0.0.0"
    port: int = 8080
    db_path: Path = BASE_DIR / "data" / "cloudpulse.db"
    jwt_secret: str = "cloudpulse-dev-secret-change-in-prod"
    jwt_ttl_seconds: int = 8 * 3600
    environment: str = "dev"
    seed_on_empty: bool = True

    @classmethod
    def from_env(cls) -> "AppConfig":
        db_raw = os.getenv("CLOUDPULSE_DB_PATH", str(BASE_DIR / "data" / "cloudpulse.db"))
        return cls(
            host=os.getenv("CLOUDPULSE_HOST", "0.0.0.0"),
            port=int(os.getenv("CLOUDPULSE_PORT", "8080")),
            db_path=Path(db_raw),
            jwt_secret=os.getenv("CLOUDPULSE_JWT_SECRET", "cloudpulse-dev-secret-change-in-prod"),
            jwt_ttl_seconds=int(os.getenv("CLOUDPULSE_JWT_TTL", str(8 * 3600))),
            environment=os.getenv("CLOUDPULSE_ENV", "dev"),
            seed_on_empty=os.getenv("CLOUDPULSE_SEED", "true").lower() in ("1", "true", "yes"),
        )
