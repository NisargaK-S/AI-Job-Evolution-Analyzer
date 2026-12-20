"""API contract (v1). Field names are camelCase on the wire."""
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

API_VERSION = "1.0.0"
DISCLAIMER = "AI exposure estimate based on occupational data. It is not a prediction that any job will disappear."


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# ---------- requests ----------
class MatchRequest(ApiModel):
    job_title: str = Field(min_length=2, max_length=120)


class AnalyzeRequest(ApiModel):
    job_title: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=3000)
    skills: list[str] = Field(default_factory=list, max_length=50)
    confirmed_onet_code: str | None = Field(default=None, pattern=r"^\d{2}-\d{4}\.\d{2}$")
    confirmed_onet_title: str | None = Field(default=None, max_length=200)
    force_custom: bool = False          # true = skip O*NET matching and analyse the title as a custom role

    @field_validator("job_title", "description")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("skills")
    @classmethod
    def _clean_skills(cls, v: list[str]) -> list[str]:
        out = [s.strip() for s in v if s and s.strip()]
        if any(len(s) > 80 for s in out):
            raise ValueError("each skill must be 80 characters or fewer")
        return out


# ---------- shared ----------
class Candidate(ApiModel):
    onet_code: str
    onet_title: str
    matched_alias: str | None = None
    similarity_score: float | None = None
    match_type: str | None = None
    explanation: str | None = None


class Resolution(ApiModel):
    status: str                          # matched | ambiguous | generic
    needs_confirmation: bool
    input_title: str
    onet_code: str | None = None
    onet_title: str | None = None
    match_score: float | None = None
    candidates: list[Candidate] = []


class ApiWarning(ApiModel):
    code: str
    severity: str                        # info | medium | high
    message: str


# ---------- responses ----------
class MatchResponse(ApiModel):
    resolution: Resolution


class TitlesResponse(ApiModel):
    suggestions: list[Candidate]


class Ratings(ApiModel):
    tool_coverage: float | None = None
    trend_momentum: float | None = None
    judgment_reliance: float | None = None


class Task(ApiModel):
    id: str
    text: str
    importance: float | None = None
    relevance: float | None = None
    frequency: float | None = None
    priority: float | None = None
    ratings_source: str | None = None
    provenance: str | None = None
    ratings: Ratings
    rationale: str | None = None
    signal_status: str | None = None
    evidence_dimensions: str | None = None
    classification_provenance: str | None = None
    automation_potential: float | None = None
    human_dependency: float | None = None
    exposure_score: float | None = None          # null when evidence is insufficient
    classification: str                          # e.g. Highly Automatable | AI-augmented | Human-dependent | Insufficient evidence
    included_in_aggregate: bool
    score_status: str | None = None
    rank: float | None = None


class Skill(ApiModel):
    skill: str
    category: str | None = None
    priority: str | None = None
    source: str | None = None
    best_user_match: str | None = None
    similarity: float | None = None
    status: str                                  # Have | Partial | Missing | Not provided
    reason: str | None = None


class SkillGap(ApiModel):
    user_skills_provided: bool
    have: list[Skill] = []
    partial: list[Skill] = []
    missing: list[Skill] = []
    not_provided: list[Skill] = []


class Career(ApiModel):
    title: str
    onet_code: str | None = None
    similarity: float | None = None
    reason: str | None = None


class Resource(ApiModel):
    skill: str
    status: str | None = None
    why_it_matters: str | None = None
    mode: str | None = None                      # personalized_gaps | suggested_profile
    title: str
    url: str
    provider: str | None = None
    description: str | None = None
    verified: bool = False


class Overall(ApiModel):
    score: float | None                          # headline score
    source: str                                  # engine (no model configured) | model (trained model is the headline) | engine_fallback (model configured but not usable, see warnings)
    band: str | None = None                      # low | moderate | high, relative to the cut-offs for this source; null when the score is only a generic estimate


class Evidence(ApiModel):
    signal_mode: str | None = None
    task_source: str | None = None
    ratings_source: str | None = None
    score_composition: str | None = None
    official_only_score: float | None = None
    blended_score: float | None = None
    tasks_analyzed: int | None = None
    rag_docs_used: int | None = None
    task_coverage: dict[str, Any] = {}
    classification_coverage: dict[str, Any] = {}
    onet_rating_coverage: dict[str, Any] = {}
    task_provenance: dict[str, Any] = {}
    rag_usage: dict[str, Any] = {}
    timings_s: dict[str, Any] = {}


class AnalyzeResponse(ApiModel):
    occupation: Resolution
    overall: Overall
    engine_score: float | None                   # task-level engine score, always present
    model_score: float | None = None             # trained-model prediction, null when no model score was produced
    model_typical_error: float | None = None     # typical error of the model in points (0-100 scale, held-out MAE); null unless modelScore is set
    evidence: Evidence
    tasks: list[Task]
    skill_gap: SkillGap
    related_careers: list[Career]
    learning_resources: list[Resource]
    warnings: list[ApiWarning]
    disclaimer: str = DISCLAIMER


class Health(ApiModel):
    status: str                                  # idle | loading | ready | failed
    engine_ready: bool
    model_loaded: bool = False                   # true only when the trained model really loaded
    version: str = API_VERSION
    error: str | None = None
    init_timings_s: dict[str, Any] = {}
