"""Reliable Groq LLM client with temperature=0, JSON mode, Pydantic validation, retries, and SQLite caching."""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import time
from pathlib import Path
from typing import Any, Callable, TypeVar

from pydantic import BaseModel

from .config import Settings
from .validation import extract_json

logger = logging.getLogger(__name__)

TModel = TypeVar("TModel", bound=BaseModel)

try:
    from groq import Groq
except ImportError:  # pragma: no cover
    Groq = None  # type: ignore[assignment,misc]


class PromptCache:
    """SQLite-backed prompt cache keyed by SHA-256 of request parameters."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS llm_cache (
                    cache_key TEXT PRIMARY KEY,
                    model TEXT NOT NULL,
                    response_text TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )

    @staticmethod
    def make_key(
        model: str,
        temperature: float,
        json_mode: bool,
        system_message: str,
        prompt: str,
    ) -> str:
        payload = json.dumps(
            {
                "model": model,
                "temperature": temperature,
                "json_mode": json_mode,
                "system_message": system_message,
                "prompt": prompt,
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, key: str) -> str | None:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT response_text FROM llm_cache WHERE cache_key = ?", (key,)
            ).fetchone()
            return row[0] if row else None

    def set(self, key: str, model: str, response_text: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO llm_cache (cache_key, model, response_text, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (key, model, response_text, time.time()),
            )


def _is_permanent_error(exc: Exception) -> bool:
    """Return True for non-retryable client/auth/validation errors (400, 401, 403, 404, 422)."""
    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int) and status_code in {400, 401, 403, 404, 422}:
        return True
    name = type(exc).__name__.lower()
    if any(k in name for k in ("authentication", "permission", "badrequest", "notfound", "unprocessable")):
        return True
    msg = str(exc).lower()
    if any(k in msg for k in ("invalid api key", "unauthorized", "authentication", "401")):
        return True
    return False


class LLMClient:
    """Wrapper around Groq chat completions with deterministic caching and structured validation."""

    def __init__(
        self,
        settings: Settings,
        client: Any | None = None,
    ) -> None:
        self.settings = settings
        self.model = settings.groq_model
        self._client = client
        if self._client is None and settings.groq_api_key and Groq is not None:
            self._client = Groq(
                api_key=settings.groq_api_key,
                timeout=settings.llm_timeout_seconds,
            )

        self.cache = (
            PromptCache(settings.cache_dir / "llm_cache.sqlite")
            if settings.llm_cache_enabled
            else None
        )

    @property
    def is_available(self) -> bool:
        return self._client is not None and bool(self.model)

    def complete(
        self,
        prompt: str,
        system_message: str = "Return valid JSON only.",
        temperature: float | None = None,
        max_tokens: int = 4000,
        json_mode: bool = True,
        use_cache: bool = True,
    ) -> str | None:
        """Execute a chat completion with caching and exponential-backoff retries."""
        if not self.is_available:
            return None

        temp = self.settings.llm_temperature if temperature is None else temperature
        cache_key = (
            PromptCache.make_key(self.model, temp, json_mode, system_message, prompt)
            if (self.cache is not None and use_cache)
            else None
        )

        if cache_key and self.cache is not None:
            cached = self.cache.get(cache_key)
            if cached is not None:
                return cached

        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt},
        ]

        last_err: Exception | None = None
        for attempt in range(self.settings.llm_max_retries):
            try:
                kwargs: dict[str, Any] = {
                    "model": self.model,
                    "messages": messages,
                    "temperature": temp,
                    "max_tokens": max_tokens,
                    "timeout": self.settings.llm_timeout_seconds,
                }
                if json_mode:
                    kwargs["response_format"] = {"type": "json_object"}

                try:
                    response = self._client.chat.completions.create(**kwargs)
                except Exception as inner_exc:
                    err_str = str(inner_exc).lower()
                    # Fallback if mock/provider rejects response_format or per-call timeout kwarg
                    retried_clean = False
                    if json_mode and "response_format" in err_str:
                        kwargs.pop("response_format", None)
                        retried_clean = True
                    if "timeout" in err_str and "unexpected keyword" in err_str:
                        kwargs.pop("timeout", None)
                        retried_clean = True
                    if retried_clean:
                        response = self._client.chat.completions.create(**kwargs)
                    else:
                        raise

                content = response.choices[0].message.content
                if content and cache_key and self.cache is not None:
                    self.cache.set(cache_key, self.model, content)
                return content
            except Exception as exc:
                last_err = exc
                if _is_permanent_error(exc):
                    logger.error(
                        "Permanent LLM error (%s); skipping retries and using fallback.",
                        type(exc).__name__,
                    )
                    return None
                delay = self.settings.llm_retry_base_delay * (2**attempt)
                logger.warning(
                    "LLM call attempt %d/%d failed (%s). Retrying in %.1fs.",
                    attempt + 1,
                    self.settings.llm_max_retries,
                    type(exc).__name__,
                    delay,
                )
                if attempt + 1 < self.settings.llm_max_retries:
                    time.sleep(delay)

        logger.error("LLM call exhausted retries: %s", type(last_err).__name__ if last_err else "unknown")
        return None

    def complete_structured(
        self,
        prompt: str,
        schema: type[TModel],
        system_message: str = "Return valid JSON only.",
        max_tokens: int = 4000,
        extra_validator: Callable[[Any], tuple[TModel | None, list[str]]] | None = None,
    ) -> TModel | None:
        """
        Call LLM and validate output against a Pydantic schema (with one repair retry on bad JSON).
        """
        if not self.is_available:
            return None

        for attempt in range(2):
            use_cache = attempt == 0
            effective_prompt = prompt if attempt == 0 else (
                f"{prompt}\n\nIMPORTANT: Your previous response was invalid JSON or failed schema validation. "
                "Return ONLY a single valid JSON object matching the exact schema."
            )
            raw = self.complete(
                prompt=effective_prompt,
                system_message=system_message,
                temperature=self.settings.llm_temperature,
                max_tokens=max_tokens,
                json_mode=True,
                use_cache=use_cache,
            )
            if not raw:
                return None

            parsed = extract_json(raw)
            if parsed is None:
                continue

            if extra_validator is not None:
                validated, errors = extra_validator(parsed)
                if validated is not None and not errors:
                    return validated
                logger.warning("Structured validation failed: %s", errors)
                continue

            try:
                return schema.model_validate(parsed)
            except Exception as exc:
                logger.warning("Pydantic validation failed: %s", exc)

        return None
