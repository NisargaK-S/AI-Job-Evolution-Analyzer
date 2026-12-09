"""Cross-platform configuration management using pathlib and environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


def _find_repo_root() -> Path:
    """Resolve the repository root directory."""
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables with safe defaults."""

    repo_root: Path = field(default_factory=_find_repo_root)
    data_dir: Path = field(default=None)  # type: ignore[assignment]
    cache_dir: Path = field(default=None)  # type: ignore[assignment]
    rag_index_dir: Path = field(default=None)  # type: ignore[assignment]

    groq_api_key: str = field(default="")
    groq_model: str = field(default="llama-3.3-70b-versatile")
    llm_temperature: float = field(default=0.0)
    llm_timeout_seconds: float = field(default=30.0)
    llm_max_retries: int = field(default=3)
    llm_retry_base_delay: float = field(default=1.0)
    llm_cache_enabled: bool = field(default=True)

    embedding_model_name: str = field(default="all-MiniLM-L6-v2")

    skill_have_threshold: float = field(default=0.75)
    skill_partial_threshold: float = field(default=0.50)

    max_tasks_per_role: int = field(default=8)
    max_skills_per_role: int = field(default=10)
    max_learning_skills: int = field(default=4)

    tavily_api_key: str = field(default="")

    gradio_share: bool = field(default=False)
    gradio_server_name: str = field(default="0.0.0.0")
    gradio_server_port: int = field(default=7860)

    def __post_init__(self) -> None:
        if self.data_dir is None:
            object.__setattr__(
                self,
                "data_dir",
                Path(os.environ.get("DATA_DIR", str(self.repo_root / "data"))),
            )
        if self.cache_dir is None:
            object.__setattr__(
                self,
                "cache_dir",
                Path(os.environ.get("CACHE_DIR", str(self.repo_root / ".cache"))),
            )
        if self.rag_index_dir is None:
            object.__setattr__(
                self,
                "rag_index_dir",
                Path(
                    os.environ.get(
                        "RAG_INDEX_DIR",
                        str(Path(self.cache_dir) / "rag_index"),
                    )
                ),
            )


def get_settings(env_file: Path | None = None) -> Settings:
    """Load settings from environment (and optional .env file)."""
    repo_root = _find_repo_root()
    if load_dotenv is not None:
        target_env = env_file or (repo_root / ".env")
        if target_env.exists():
            load_dotenv(dotenv_path=target_env, override=False)

    return Settings(
        repo_root=repo_root,
        groq_api_key=os.environ.get("GROQ_API_KEY", "").strip(),
        groq_model=os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
        or "llama-3.3-70b-versatile",
        embedding_model_name=os.environ.get(
            "EMBEDDING_MODEL", "all-MiniLM-L6-v2"
        ).strip()
        or "all-MiniLM-L6-v2",
        skill_have_threshold=float(
            os.environ.get("SKILL_HAVE_THRESHOLD", "0.75")
        ),
        skill_partial_threshold=float(
            os.environ.get("SKILL_PARTIAL_THRESHOLD", "0.50")
        ),
        tavily_api_key=os.environ.get("TAVILY_API_KEY", "").strip(),
        gradio_share=os.environ.get("GRADIO_SHARE", "false").lower() == "true",
        gradio_server_name=os.environ.get("GRADIO_SERVER_NAME", "0.0.0.0"),
        gradio_server_port=int(os.environ.get("GRADIO_SERVER_PORT", "7860")),
    )
