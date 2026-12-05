from __future__ import annotations
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _b(name: str, default: bool = False) -> bool:
    v = os.environ.get(name)
    return default if v is None else v.lower() in ("1", "true", "yes", "on")


class Settings:
    """Environment-driven settings. Read on access so tests can override os.environ."""

    @property
    def data_dir(self) -> Path:
        p = Path(os.environ.get("VGOH_DATA_DIR", ROOT / "data")).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def database_url(self) -> str:
        url = os.environ.get("DATABASE_URL")
        if url:
            if url.startswith("postgres://"):
                url = "postgresql://" + url[len("postgres://"):]
            if url.startswith("postgresql://"):  # pin the driver we ship (psycopg2); SQLAlchemy's default may differ by version
                url = "postgresql+psycopg2://" + url[len("postgresql://"):]
            return url
        return f"sqlite:///{self.data_dir / 'vgoh.sqlite'}"

    @property
    def media_dir(self) -> Path:
        p = self.data_dir / "media"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def remote_dir(self) -> Path:
        p = self.data_dir / "mock_remote"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def tick_seconds(self) -> float:
        return float(os.environ.get("VGOH_TICK_SECONDS", "0.5"))

    @property
    def max_upload_bytes(self) -> int:
        return int(os.environ.get("VGOH_MAX_UPLOAD_BYTES", str(200 * 1024 * 1024)))

    @property
    def cookie_secure(self) -> bool:
        return _b("VGOH_COOKIE_SECURE", False)

    @property
    def registration_open(self) -> bool:
        return os.environ.get("VGOH_REGISTRATION", "open") != "closed"

    @property
    def allow_private_provider_hosts(self) -> bool:
        return _b("VGOH_ALLOW_PRIVATE_PROVIDER_HOSTS", False)

    @property
    def run_worker(self) -> bool:
        return _b("VGOH_RUN_WORKER", True)

    @property
    def cors_origins(self) -> list[str]:
        return [o for o in os.environ.get("VGOH_CORS_ORIGINS", "").split(",") if o]

    @property
    def frontend_dir(self) -> Path:
        return Path(os.environ.get("VGOH_FRONTEND_DIR", ROOT / "frontend" / "out"))

    @property
    def mock_fast(self) -> bool:
        return _b("VGOH_MOCK_FAST", False)

    # --- render-engine (code-rendered films: headless Chrome frames -> ffmpeg, offline Kokoro voice) ---
    @property
    def render_engine_dir(self) -> Path:
        return Path(os.environ.get("VGOH_RENDER_ENGINE_DIR", str(ROOT / "render-engine"))).resolve()

    @property
    def render_engine_enabled(self) -> bool:
        """Feature switch. Set VGOH_RENDER_ENGINE=0 to hide the provider entirely."""
        return _b("VGOH_RENDER_ENGINE", True)

    @property
    def render_engine_jobs_dir(self) -> Path:
        p = self.data_dir / "render_engine_jobs"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def render_engine_node(self) -> str | None:
        """Node executable for the render engine (default: `node` on PATH)."""
        return os.environ.get("VGOH_RENDER_ENGINE_NODE") or None

    @property
    def render_engine_ffmpeg_dir(self) -> str | None:
        """Directory that holds the ffmpeg/ffprobe the render engine must use (prepended to PATH), when they are not on PATH."""
        return os.environ.get("VGOH_RENDER_ENGINE_FFMPEG_DIR") or None

    @property
    def render_engine_python(self) -> str | None:
        """Python that has kokoro-onnx (for the offline voice). Default: <dir>/.venv/bin/python, else the backend's python."""
        return os.environ.get("VGOH_RENDER_ENGINE_PYTHON") or None

    @property
    def render_engine_max_seconds(self) -> float:
        """Longest single clip the engine will render (a free CPU host is slow); longer scenes are trimmed."""
        return float(os.environ.get("VGOH_RENDER_ENGINE_MAX_SECONDS", "60"))

    @property
    def render_engine_timeout(self) -> float:
        return float(os.environ.get("VGOH_RENDER_ENGINE_TIMEOUT", "900"))

    # --- speech-to-text word alignment (caption timing with the user's own STT key; app/media/stt.py) ---
    @property
    def stt_poll_interval(self) -> float:
        return float(os.environ.get("VGOH_STT_POLL_INTERVAL", "2.0"))

    @property
    def stt_timeout(self) -> float:
        return float(os.environ.get("VGOH_STT_TIMEOUT", "1800"))

    @property
    def stt_delete_after(self) -> bool:
        """Delete the remote file/transcription after pulling the words (fewer credits, cleaner account)."""
        return _b("VGOH_STT_DELETE_AFTER", True)


settings = Settings()
