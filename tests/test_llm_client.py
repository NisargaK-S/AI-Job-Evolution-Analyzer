"""Unit tests for LLM client: structured JSON, validation, retries, and caching."""

import json
from pathlib import Path
from types import SimpleNamespace

from ai_job_analyzer.config import Settings
from ai_job_analyzer.llm_client import LLMClient
from ai_job_analyzer.validation import TaskListResponse, validate_task_signals_payload


class _FakeCompletions:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=item))]
        )


class _FakeGroq:
    def __init__(self, responses):
        self.chat = SimpleNamespace(completions=_FakeCompletions(responses))


def test_valid_structured_json_and_cache(tmp_path: Path):
    settings = Settings(
        repo_root=tmp_path,
        cache_dir=tmp_path / ".cache",
        groq_api_key="dummy-test-key",
        llm_retry_base_delay=0.01,
    )
    payload = json.dumps({"tasks": [{"task_id": 1, "task": "Inspect water pipes"}]})
    fake = _FakeGroq([payload])
    client = LLMClient(settings, client=fake)

    res1 = client.complete_structured("prompt1", TaskListResponse)
    res2 = client.complete_structured("prompt1", TaskListResponse)
    assert res1 is not None and res1.tasks[0].task == "Inspect water pipes"
    assert res2 is not None
    assert fake.chat.completions.calls == 1  # second call served from SQLite cache


def test_retry_on_transient_failure_and_malformed_json(tmp_path: Path):
    settings = Settings(
        repo_root=tmp_path,
        cache_dir=tmp_path / ".cache",
        groq_api_key="dummy-test-key",
        llm_max_retries=2,
        llm_retry_base_delay=0.01,
    )
    valid = json.dumps({"tasks": [{"task_id": 1, "task": "Repair leaks"}]})
    fake = _FakeGroq([RuntimeError("rate limit"), "not json", valid])
    client = LLMClient(settings, client=fake)

    res = client.complete_structured("prompt2", TaskListResponse)
    assert res is not None
    assert res.tasks[0].task == "Repair leaks"
    assert fake.chat.completions.calls == 3


def test_validate_task_signals_rejects_out_of_range_and_duplicates():
    bad_range = {
        "task_signals": [
            {"task_id": 1, "tool_coverage": 9, "trend_momentum": 3, "judgment_reliance": 3}
        ]
    }
    parsed, errors = validate_task_signals_payload(bad_range, [1])
    assert parsed is None and errors

    dup_and_missing = {
        "task_signals": [
            {"task_id": 1, "tool_coverage": 3, "trend_momentum": 3, "judgment_reliance": 3},
            {"task_id": 1, "tool_coverage": 3, "trend_momentum": 3, "judgment_reliance": 3},
        ]
    }
    parsed2, errors2 = validate_task_signals_payload(dup_and_missing, [1, 2])
    assert parsed2 is None
    assert any("Duplicate" in e for e in errors2)
    assert any("Missing" in e for e in errors2)


class _AuthError(Exception):
    status_code = 401


def test_permanent_auth_error_does_not_retry(tmp_path: Path):
    settings = Settings(
        repo_root=tmp_path,
        cache_dir=tmp_path / ".cache",
        groq_api_key="bad-key",
        llm_max_retries=3,
        llm_retry_base_delay=0.01,
    )
    fake = _FakeGroq([_AuthError("Invalid API Key")])
    client = LLMClient(settings, client=fake)
    assert client.complete("prompt_auth") is None
    assert fake.chat.completions.calls == 1  # Fail-fast without retrying


def test_timeout_and_rate_limit_retry_then_fallback(tmp_path: Path):
    settings = Settings(
        repo_root=tmp_path,
        cache_dir=tmp_path / ".cache",
        groq_api_key="dummy-key",
        llm_timeout_seconds=30.0,
        llm_max_retries=3,
        llm_retry_base_delay=0.01,
    )
    fake = _FakeGroq([TimeoutError("timed out"), RuntimeError("429 rate limit"), TimeoutError("timed out")])
    client = LLMClient(settings, client=fake)
    assert client.complete("prompt_timeout") is None
    assert fake.chat.completions.calls == 3

    # Malformed JSON across repair attempt returns None cleanly
    fake_bad_json = _FakeGroq(["{bad json", "still not json"])
    client2 = LLMClient(settings, client=fake_bad_json)
    assert client2.complete_structured("prompt_bad_json", TaskListResponse) is None
