from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"  # development | production
    personal_mode: bool = False  # local single-user mode; never enable on a public server
    mock_mode: bool = False
    data_dir: Path = Path("./data")
    database_url: str = "sqlite:///./data/viralcut.db"

    # Secrets (never commit). In production these MUST be set.
    jwt_secret: str = "dev-only-change-me"
    encryption_key: str = ""
    download_signing_secret: str = "dev-only-signing-secret"

    cors_origins: str = "http://localhost:3000"
    max_upload_mb: int = 500
    allowed_extensions: str = ".mp4,.mov,.mkv,.webm"
    rate_limit_per_minute: int = 120
    download_url_ttl_seconds: int = 900
    temp_file_ttl_hours: int = 24
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def ext_list(self) -> list[str]:
        return [e.strip().lower() for e in self.allowed_extensions.split(",")]

    def validate_for_production(self) -> None:
        if not self.is_production:
            return
        problems = []
        if self.personal_mode:
            problems.append("PERSONAL_MODE is local-only and must be disabled in production")
        if self.jwt_secret.startswith("dev-only"):
            problems.append("JWT_SECRET must be set")
        if not self.encryption_key:
            problems.append("ENCRYPTION_KEY must be set")
        if self.download_signing_secret.startswith("dev-only"):
            problems.append("DOWNLOAD_SIGNING_SECRET must be set")
        if self.mock_mode:
            problems.append("MOCK_MODE is not allowed in production")
        if problems:
            raise RuntimeError("; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
