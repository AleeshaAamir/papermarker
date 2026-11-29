"""Application configuration loaded from environment variables."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings for the Paper Marker AI Marking module."""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    ocr_confidence_threshold: int = 60
    database_path: str = "paper_marker.db"
    storage_dir: str = "storage"

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def resolved_db_path(self) -> Path:
        path = Path(self.database_path)
        return path if path.is_absolute() else BACKEND_ROOT / path

    @property
    def resolved_storage_dir(self) -> Path:
        path = Path(self.storage_dir)
        return path if path.is_absolute() else BACKEND_ROOT / path


settings = Settings()
