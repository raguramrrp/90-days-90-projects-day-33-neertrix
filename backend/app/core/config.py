from datetime import datetime, timezone
from pathlib import Path
from typing import List
from zoneinfo import ZoneInfo

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
IST_TZ = ZoneInfo("Asia/Kolkata")


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def ist_now() -> datetime:
    """Return timezone-aware Asia/Kolkata timestamp."""
    return datetime.now(IST_TZ)


def to_ist(dt: datetime | None) -> datetime | None:
    """Convert any datetime (naive treated as UTC) to Asia/Kolkata."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST_TZ)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "NEERTRIX"
    APP_ENV: str = "development"
    TIMEZONE: str = "Asia/Kolkata"
    API_V1_PREFIX: str = "/api/v1"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = f"sqlite:///{(PROJECT_ROOT / 'data' / 'neertrix.db').as_posix()}"

    JWT_SECRET_KEY: str = "neertrix-dev-secret-key-change-before-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480

    ADMIN_USERNAME: str = "admin"
    ADMIN_EMAIL: str = "admin@neertrix.local"
    ADMIN_FULL_NAME: str = "System Administrator"
    ADMIN_PASSWORD: str = "Neertrix@Admin2026"

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    MQTT_ENABLED: bool = False
    MQTT_BROKER_HOST: str = "localhost"
    MQTT_BROKER_PORT: int = 1883
    MQTT_USERNAME: str = ""
    MQTT_PASSWORD: str = ""
    MQTT_TLS_ENABLED: bool = False
    MQTT_TELEMETRY_TOPIC: str = "neertrix/+/telemetry/#"
    MQTT_COMMAND_TOPIC_PREFIX: str = "neertrix/commands"
    MQTT_ACK_TOPIC: str = "neertrix/+/ack/#"

    MODBUS_ENABLED: bool = False
    MODBUS_TIMEOUT_SECONDS: int = 5

    COMMAND_TIMEOUT_SECONDS: int = 15
    ENABLE_BACKGROUND_SCHEDULER: bool = True

    UPLOAD_DIR: str = str(PROJECT_ROOT / "data" / "uploads")
    EXPORT_DIR: str = str(PROJECT_ROOT / "data" / "exports")

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def resolve_sqlite_relative_path(cls, value: str) -> str:
        if isinstance(value, str) and value.startswith("sqlite:///./"):
            rel = value.replace("sqlite:///./", "", 1)
            return f"sqlite:///{(PROJECT_ROOT / rel).as_posix()}"
        return value

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def export_path(self) -> Path:
        p = Path(self.EXPORT_DIR)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()
