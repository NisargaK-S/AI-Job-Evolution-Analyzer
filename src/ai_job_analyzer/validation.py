"""Pydantic schemas and JSON extraction/validation for LLM outputs."""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class TaskItem(BaseModel):
    task_id: int = Field(..., ge=1)
    task: str = Field(..., min_length=3)

    @field_validator("task")
    @classmethod
    def strip_task(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Task text must be at least 3 characters.")
        return cleaned


class TaskListResponse(BaseModel):
    tasks: list[TaskItem] = Field(..., min_length=1)


class TaskSignalItem(BaseModel):
    task_id: int = Field(..., ge=1)
    tool_coverage: int = Field(..., ge=1, le=5)
    trend_momentum: int = Field(..., ge=1, le=5)
    judgment_reliance: int = Field(..., ge=1, le=5)
    rationale: str = Field(default="LLM task-level assessment.")
    evidence_dimensions: list[str] = Field(default_factory=list)

    @field_validator("tool_coverage", "trend_momentum", "judgment_reliance", mode="before")
    @classmethod
    def coerce_bounded_int(cls, v: Any) -> int:
        if isinstance(v, bool):
            raise ValueError("Boolean is not a valid 1-5 score.")
        num = float(v)
        if not (1.0 <= num <= 5.0):
            raise ValueError(f"Signal score {num} out of valid range [1, 5].")
        return int(round(num))


class TaskSignalsResponse(BaseModel):
    task_signals: list[TaskSignalItem] = Field(..., min_length=1)


class SkillItem(BaseModel):
    skill: str = Field(..., min_length=1)
    status: Literal["Have", "Partial", "Missing"] = "Missing"
    reason: str = Field(default="")


class SkillListResponse(BaseModel):
    skills: list[SkillItem] = Field(..., min_length=1)


class CareerItem(BaseModel):
    title: str = Field(..., min_length=1)
    reason: str = Field(default="")


class CareerListResponse(BaseModel):
    careers: list[CareerItem] = Field(..., min_length=1)


def extract_json(text: str | None) -> Any:
    """Extract the first valid JSON object or array from raw LLM text."""
    if not text:
        return None

    cleaned = str(text).strip()
    cleaned = re.sub(r"```json", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"```", "", cleaned).strip()

    try:
        return json.loads(cleaned)
    except Exception:
        pass

    for pattern in (r"\{.*\}", r"\[.*\]"):
        match = re.search(pattern, cleaned, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except Exception:
                continue

    return None


def validate_task_signals_payload(
    raw_payload: Any,
    expected_task_ids: list[int],
) -> tuple[TaskSignalsResponse | None, list[str]]:
    """
    Validate a parsed JSON payload against TaskSignalsResponse and check
    for duplicate or missing task_ids.
    """
    errors: list[str] = []
    if not isinstance(raw_payload, dict):
        return None, ["Payload is not a JSON object."]

    try:
        parsed = TaskSignalsResponse.model_validate(raw_payload)
    except Exception as exc:
        return None, [f"Schema validation error: {exc}"]

    seen_ids: set[int] = set()
    dup_ids: list[int] = []
    for item in parsed.task_signals:
        if item.task_id in seen_ids:
            dup_ids.append(item.task_id)
        seen_ids.add(item.task_id)

    if dup_ids:
        errors.append(f"Duplicate task_ids found: {sorted(set(dup_ids))}")

    expected_set = set(expected_task_ids)
    missing_ids = sorted(expected_set - seen_ids)
    if missing_ids:
        errors.append(f"Missing task_ids: {missing_ids}")

    if errors:
        return None, errors

    return parsed, []
