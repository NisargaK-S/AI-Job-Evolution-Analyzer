"""Thin wrapper around the engine. Does NOT change any scoring, evidence or RAG logic:
it calls JobEvolutionPipeline and converts its output into the API contract."""
import json
import logging
import os
import sys
import threading
from typing import Any

from pydantic.alias_generators import to_camel

from .errors import ApiError
from .schemas import (AnalyzeRequest, AnalyzeResponse, ApiWarning, Candidate, Career, Evidence, Health,
                      MatchResponse, Overall, Ratings, Resolution, Resource, Skill, SkillGap, Task)
from .settings import Settings

logger = logging.getLogger("service")

LOW_MATCH = 0.60            # below this the match is flagged as low confidence (agree the value with the team)
BAND_LOW, BAND_HIGH = 35, 65  # PLACEHOLDER thresholds for band labels; agree with the team before the UI relies on them


def camelize(o: Any) -> Any:
    if isinstance(o, dict):
        return {to_camel(str(k)): camelize(v) for k, v in o.items()}
    if isinstance(o, list):
        return [camelize(v) for v in o]
    return o


def _records(df) -> list[dict]:
    """DataFrame -> list of dicts. NaN becomes None (valid JSON)."""
    return [] if df is None else json.loads(df.to_json(orient="records"))


def to_raw(result) -> dict:
    """Engine AnalysisResult -> plain dict (the same shape as backend/samples/*.json)."""
    return {
        "resolution": result.resolution, "overall_score": result.overall_score, "metadata": result.metadata,
        "resources": result.resources, "analysis": _records(result.analysis_df),
        "skills": _records(result.skills_df), "careers": _records(result.careers_df),
    }


# ---------- mapping ----------
def build_resolution(res: dict) -> Resolution:
    return Resolution(
        status=str(res.get("status", "generic")),
        needs_confirmation=bool(res.get("needs_confirmation", False)),
        input_title=str(res.get("input_title", "")),
        onet_code=res.get("onet_code"), onet_title=res.get("onet_title"), match_score=res.get("match_score"),
        candidates=[Candidate(**{k: c.get(k) for k in Candidate.model_fields if k in c}) for c in res.get("candidates", [])],
    )


def build_match_response(res: dict) -> MatchResponse:
    return MatchResponse(resolution=build_resolution(res))


def _task(r: dict) -> Task:
    return Task(
        id=str(r.get("Task ID", "")), text=r.get("Task") or "", importance=r.get("Importance"),
        relevance=r.get("Relevance"), frequency=r.get("Frequency"), priority=r.get("Task_Priority"),
        ratings_source=r.get("Ratings_Source"), provenance=r.get("Task_Provenance"),
        ratings=Ratings(tool_coverage=r.get("tool_coverage"), trend_momentum=r.get("trend_momentum"),
                        judgment_reliance=r.get("judgment_reliance")),
        rationale=r.get("rationale"), signal_status=r.get("Signal_Status"),
        evidence_dimensions=r.get("Evidence_Dimensions"), classification_provenance=r.get("Classification_Provenance"),
        automation_potential=r.get("Automation_Potential"), human_dependency=r.get("Human_Dependency"),
        exposure_score=r.get("Exposure_Score"), classification=r.get("Classification") or "Unknown",
        included_in_aggregate=bool(r.get("Included_In_Aggregate")), score_status=r.get("Score_Status"),
        rank=r.get("Exposure_Rank"),
    )


def _skill(r: dict) -> Skill:
    best = r.get("Best_User_Match")
    return Skill(skill=r.get("Skill") or "", category=r.get("Category"), priority=r.get("Priority"),
                 source=r.get("Source"), best_user_match=None if best in (None, "", "\u2014") else best,
                 similarity=r.get("Similarity"), status=r.get("Status") or "Not provided", reason=r.get("Reason"))


def _skill_gap(rows: list[dict]) -> SkillGap:
    gap = SkillGap(user_skills_provided=any(r.get("Status") != "Not provided" for r in rows))
    buckets = {"Have": gap.have, "Partial": gap.partial, "Missing": gap.missing}
    for r in rows:
        s = _skill(r)
        buckets.get(s.status, gap.not_provided).append(s)
    return gap


def _resource(r: dict) -> Resource:
    return Resource(skill=r.get("skill", ""), status=r.get("status"), why_it_matters=r.get("why_it_matters"),
                    mode=r.get("mode"), title=r.get("title", ""), url=r.get("url", ""), provider=r.get("provider"),
                    description=r.get("description"), verified=str(r.get("verified", "")).lower() == "true")


def _band(score: float | None, status: str) -> str | None:
    if score is None or status == "generic":
        return None
    return "low" if score < BAND_LOW else "high" if score >= BAND_HIGH else "moderate"


def build_warnings(res: dict, meta: dict, tasks: list[Task]) -> list[ApiWarning]:
    w: list[ApiWarning] = []
    status, score = res.get("status"), res.get("match_score") or 0.0
    if status == "generic":
        w.append(ApiWarning(code="NO_ONET_MATCH", severity="high",
                            message="No O*NET occupation matched this title. The score is a generic estimate, not based on an official occupation."))
    elif status == "ambiguous":
        if score < LOW_MATCH:
            w.append(ApiWarning(code="LOW_CONFIDENCE_MATCH", severity="medium",
                                message=f"The closest occupation ('{res.get('onet_title')}') is only a weak match ({score:.2f}). Check the title or choose another occupation."))
        elif res.get("needs_confirmation"):
            w.append(ApiWarning(code="MATCH_NOT_CONFIRMED", severity="info",
                                message=f"Analysed as '{res.get('onet_title')}'. Confirm the occupation if it is not the right one."))
    if "fallback" in str(meta.get("signal_mode", "")).lower():
        w.append(ApiWarning(code="HEURISTIC_SCORING", severity="medium",
                            message="Task ratings come from the engine's offline heuristic rather than an LLM, so scores are rough estimates."))
    excluded = [t for t in tasks if not t.included_in_aggregate]
    if excluded:
        w.append(ApiWarning(code="INSUFFICIENT_EVIDENCE_TASKS", severity="medium",
                            message=f"{len(excluded)} task(s) had insufficient evidence and are excluded from the overall score."))
    if (meta.get("task_coverage_summary") or {}).get("incomplete_evidence"):
        w.append(ApiWarning(code="INCOMPLETE_EVIDENCE", severity="medium", message="The available evidence for this role is incomplete."))
    if meta.get("task_source") not in (None, "O*NET"):
        w.append(ApiWarning(code="ESTIMATED_TASKS", severity="medium",
                            message="Tasks for this role are estimates (not official O*NET tasks)."))
    return w


def build_analyze_response(raw: dict) -> AnalyzeResponse:
    res, meta = raw.get("resolution") or {}, raw.get("metadata") or {}
    tasks = [_task(r) for r in raw.get("analysis", [])]
    engine_score = raw.get("overall_score", meta.get("overall_score"))
    evidence = Evidence(
        signal_mode=meta.get("signal_mode"), task_source=meta.get("task_source"), ratings_source=meta.get("ratings_source"),
        score_composition=meta.get("score_composition"), official_only_score=meta.get("official_only_score"),
        blended_score=meta.get("blended_score"), tasks_analyzed=meta.get("tasks_analyzed"), rag_docs_used=meta.get("rag_docs_used"),
        task_coverage=camelize(meta.get("task_coverage_summary") or {}),
        classification_coverage=camelize(meta.get("classification_coverage") or {}),
        onet_rating_coverage=camelize(meta.get("onet_rating_coverage") or {}),
        task_provenance=camelize(meta.get("task_provenance_summary") or {}),
        rag_usage=camelize(meta.get("rag_usage") or {}), timings_s=camelize(meta.get("timings_s") or {}),
    )
    # Phase 4 plugs in here: headline score from the trained model, engine score as fallback.
    overall = Overall(score=engine_score, source="engine", band=_band(engine_score, str(res.get("status"))))
    return AnalyzeResponse(
        occupation=build_resolution(res), overall=overall, engine_score=engine_score, evidence=evidence, tasks=tasks,
        skill_gap=_skill_gap(raw.get("skills", [])),
        related_careers=[Career(title=c.get("Career", ""), onet_code=c.get("Target_Code"), similarity=c.get("Similarity"),
                                reason=c.get("Reason")) for c in raw.get("careers", [])],
        learning_resources=[_resource(r) for r in raw.get("resources", [])],
        warnings=build_warnings(res, meta, tasks),
    )


# ---------- engine holder ----------
class EngineService:
    def __init__(self, settings: Settings, pipeline: Any | None = None):
        self.settings = settings
        self._pipeline = pipeline
        self.state = "ready" if pipeline is not None else "idle"
        self.error: str | None = None
        self._lock = threading.Lock()      # the engine is not known to be thread-safe: one call at a time

    @property
    def ready(self) -> bool:
        return self.state == "ready"

    def start_background(self) -> None:
        self.state = "loading"
        threading.Thread(target=self._load, name="engine-loader", daemon=True).start()

    def _load(self) -> None:
        try:
            root = self.settings.engine_root
            os.chdir(root)                              # the engine reads its data files relative to the repo root
            sys.path.insert(0, str(root / "src"))
            from ai_job_analyzer.pipeline import JobEvolutionPipeline
            self._pipeline = JobEvolutionPipeline(init_rag=True)
            if self.settings.warmup:
                self._pipeline.analyze(job_role="Plumber")  # triggers lazy loading so the first real request is fast
            self.state = "ready"
            logger.info("Engine ready: %s", self._pipeline.init_timings_s)
        except Exception as e:                          # noqa: BLE001
            logger.exception("Engine failed to load")
            self.state, self.error = "failed", f"{type(e).__name__}: {e}"

    def _pipe(self):
        if not self.ready:
            msg = "The analysis engine is still starting up. Try again shortly." if self.state in ("idle", "loading") \
                else "The analysis engine failed to start."
            raise ApiError(503, "ENGINE_NOT_READY", msg)
        return self._pipeline

    def health(self) -> Health:
        timings = getattr(self._pipeline, "init_timings_s", {}) if self._pipeline else {}
        return Health(status=self.state, engine_ready=self.ready, error=self.error, init_timings_s=timings)

    def match(self, job_title: str) -> MatchResponse:
        p = self._pipe()
        with self._lock:
            return build_match_response(p.suggest_occupations(job_title))

    def analyze(self, req: AnalyzeRequest) -> AnalyzeResponse:
        p = self._pipe()
        with self._lock:
            result = p.analyze(job_role=req.job_title, job_description=req.description,
                               current_skills=", ".join(req.skills), confirmed_onet_code=req.confirmed_onet_code,
                               confirmed_onet_title=req.confirmed_onet_title, force_custom=req.force_custom)
        return build_analyze_response(to_raw(result))
