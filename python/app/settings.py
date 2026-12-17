"""Settings read from python/.env (see .env.example)."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    supabase_url: str = ""
    supabase_service_key: str = ""
    # The public (publishable) key. The /api routes send it with the signed-in
    # user's own token, so the database's row-level security applies to them too.
    supabase_publishable_key: str = ""
    cors_origins: str = "http://localhost:3000"
    confidence_threshold: float = Field(default=0.70, ge=0, le=1)
    spot_check_rate: float = Field(default=0.0, ge=0, le=1)
    plate_reader: bool = True  # load OpenCV/YOLO/EasyOCR at start (set false for quick rule-only runs)
    mock_camera: bool = False  # serve test photos at /mock-camera/capture (testing without the ESP32-CAM)
    # Keep the photo of checks that go to a security officer (review/inspect), so the
    # officer can see it. Allow/deny photos are never kept. Needs review_photos_and_delete.sql.
    save_review_photos: bool = True
    # Retention: a review photo is deleted once the review is decided, and after
    # this many days at most. The sweep runs at start-up and every N minutes (0 = off).
    photo_retention_days: int = Field(default=30, ge=1)
    photo_cleanup_minutes: int = Field(default=60, ge=0)
    # The lot controller on the physical model (hardware/lot_controller). It sends
    # this key in the X-Device-Key header; empty = the /device routes are off.
    device_key: str = ""
    # The ESP32-CAM's snapshot address, e.g. http://192.168.1.50/capture. Empty with
    # MOCK_CAMERA=true = use the service's own test photos.
    camera_url: str = ""
    # The lot the model's entry gate belongs to (by name); empty = no lot on the gate event.
    gate_lot_name: str = ""
    # Campus clock for the permit hours in permit_type_lots.
    campus_timezone: str = "Asia/Beirut"
    # One line per API request (no tokens, plates or request bodies). Empty = console only.
    log_file: str = "logs/api.log"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def key_problem(self) -> str | None:
        """A plain-language problem with SUPABASE_SERVICE_KEY, or None if it looks right."""
        key = self.supabase_service_key.strip()
        if not self.supabase_url or not key:
            return "missing python/.env values"
        if key.startswith("sb_publishable_"):
            return "SUPABASE_SERVICE_KEY is the publishable key; use the secret key (sb_secret_...)"
        if not self.supabase_publishable_key.strip():
            return "SUPABASE_PUBLISHABLE_KEY is missing (the publishable key from app/.env.local)"
        return None

    @property
    def database_ready(self) -> bool:
        return self.key_problem is None


@lru_cache
def get_settings() -> Settings:
    return Settings()
