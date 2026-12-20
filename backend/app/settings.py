import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    engine_root: Path          # repo root that contains src/ai_job_analyzer and the data files
    allowed_origins: list[str]
    warmup: bool
    analyze_timeout_s: float
    max_pending: int           # jobs admitted at once (1 running + queued); more get 503 BUSY
    disagree_points: float     # |model - engine| at or above this adds a MODEL_ENGINE_DISAGREE note; 0 = off (default)
    rate_limit_heavy: int      # requests per minute per client for /v1/match and /v1/analyze (0 = off)
    rate_limit_titles: int     # requests per minute per client for /v1/titles (0 = off)
    trust_proxy: bool          # use X-Forwarded-For as the client address (only behind a proxy you control)


@lru_cache
def get_settings() -> Settings:
    if os.getenv("HF_OFFLINE", "1") == "1":
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
    origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
    return Settings(
        engine_root=Path(os.getenv("ENGINE_ROOT", BACKEND_DIR.parent)).resolve(),
        allowed_origins=origins,
        warmup=os.getenv("WARMUP", "1") == "1",
        analyze_timeout_s=float(os.getenv("ANALYZE_TIMEOUT_S", "180")),
        max_pending=int(os.getenv("MAX_PENDING", "2")),
        disagree_points=float(os.getenv("DISAGREE_POINTS", "0")),
        rate_limit_heavy=int(os.getenv("RATE_LIMIT_HEAVY", "10")),
        rate_limit_titles=int(os.getenv("RATE_LIMIT_TITLES", "120")),
        trust_proxy=os.getenv("TRUST_PROXY", "0") == "1",
    )
