from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
API_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPOSITORY_ROOT / ".env", API_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = f"sqlite:///{(REPOSITORY_ROOT / 'data' / 'mistake-notebook.db').as_posix()}"
    storage_root: Path = REPOSITORY_ROOT / "storage"
    max_upload_bytes: int = Field(default=15 * 1024 * 1024, gt=0)
    max_image_pixels: int = Field(default=40_000_000, gt=0)
    min_region_pixels: int = Field(default=4, gt=0)
    log_level: str = "INFO"

    ocr_provider: str = "paddleocr_vl_api"
    ocr_timeout_seconds: int = Field(default=120, gt=0)
    paddleocr_language: str = "ch"
    paddleocr_model_name: str = "PP-OCRv5_server_rec"
    paddleocr_access_token: SecretStr | None = None
    paddleocr_api_job_url: str = "https://paddleocr.aistudio-app.com/api/v2/ocr/jobs"
    paddleocr_vl_model: str = "PaddleOCR-VL-1.6"
    paddleocr_api_request_timeout_seconds: int = Field(default=30, gt=0)
    paddleocr_api_poll_interval_seconds: float = Field(default=5, gt=0)

    region_detection_provider: str = "manual"
    yescan_api_key_id: str | None = None
    yescan_api_key: SecretStr | None = None
    yescan_api_base_url: str = "https://scan-business.quark.cn/vision"
    yescan_timeout_seconds: int = Field(default=120, gt=0)

    problem_publisher: str = "lark_cli"
    lark_base_title: str = "小学数学错题学习库"
    lark_cli_command: str = "lark-cli"
    lark_publish_timeout_seconds: int = Field(default=120, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def runtime_identity(settings: Settings) -> str:
    """Identify this local runtime without exposing paths or database credentials."""
    value = f"recognition-v1\0{os.path.normcase(str(REPOSITORY_ROOT))}\0{settings.database_url}"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]


def configuration_identity(settings: Settings) -> str:
    """Compare effective startup settings, including rotations masked by SecretStr."""
    # Use the immutable-at-startup values in both processes. Reading .env again
    # in the server would describe a future restart, not its loaded adapters.
    values = {
        key: value.get_secret_value() if isinstance(value, SecretStr) else value
        for key, value in settings.model_dump().items()
    }
    encoded = json.dumps(values, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:24]
