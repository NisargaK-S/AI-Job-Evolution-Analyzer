"""Thin wrapper around the engine. Does NOT change any scoring, evidence or RAG logic:
it calls JobEvolutionPipeline and converts its output into the API contract."""
import json
import logging
import sys
import threading
from pathlib import Path
from typing import Any, Callable

from pydantic.alias_generators import to_camel

from .bands import band_for, low_match_cutoff
from .errors import ApiError
from .ml import MODEL_ERROR, MODEL_NOT_LOADED, ExposureScorer, ModelPrediction, ModelUnavailable
from .titles import TitleIndex
from .schemas import (AnalyzeRequest, AnalyzeResponse, ApiWarning, Candidate, Career, Evidence, Health,
                      MatchResponse, Overall, Ratings, Resolution, Resource, Skill, SkillGap, Task, TitlesResponse)
from .settings import Settings

logger = logging.getLogger("service")

DEFAULT_DISAGREE_POINTS = 0.0    # same default as Settings.disagree_points: off. The model and the task score measure different things.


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


def build_warnings(res: dict, meta: dict, tasks: list[Task]) -> list[ApiWarning]:
    w: list[ApiWarning] = []
    status, score = res.get("status"), res.get("match_score") or 0.0
    if status == "generic":
        w.append(ApiWarning(code="NO_ONET_MATCH", severity="high",
                            message="No O*NET occupation matched this title. The score is a generic estimate, not based on an official occupation."))
    elif status == "ambiguous":
        if score < low_match_cutoff():
            w.append(ApiWarning(code="LOW_CONFIDENCE_MATCH", severity="medium",
                                message=f"The closest occupation ('{res.get('onet_title')}') is only a weak match ({score:.2f}). Check the title or choose another occupation."))
        elif res.get("needs_confirmation"):
            w.append(ApiWarning(code="MATCH_NOT_CONFIRMED", severity="info",
                                message=f"Analysed as '{res.get('onet_title')}'. Confirm the occupation if it is not the right one."))
    if meta.get("score_source") == "unavailable" or meta.get("status") == "insufficient_input":
        w.append(ApiWarning(code="INSUFFICIENT_INPUT", severity="high",
                            message=str(meta.get("fallback_reason") or "").strip() if str(meta.get("fallback_reason") or "").startswith(_SAFE_REASON_PREFIXES)
                            else "Not enough information to score this role. Add a job description with day-to-day tasks."))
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


def _model_warnings(prediction: ModelPrediction | None, fallback: ModelUnavailable | None,
                    engine_score: float | None, disagree_points: float, match_status: str | None = None) -> list[ApiWarning]:
    w: list[ApiWarning] = []
    if fallback is not None:
        w.append(ApiWarning(code="MODEL_FALLBACK", severity="info" if match_status == "generic" else "medium",
                            message=f"The trained model could not score this role ({fallback.message}), so the overall score comes from the task-level engine."))
    if (disagree_points > 0 and prediction is not None and engine_score is not None
            and abs(prediction.score - engine_score) >= disagree_points):
        w.append(ApiWarning(code="MODEL_ENGINE_DISAGREE", severity="info",
                            message=f"The model estimate ({prediction.score:.1f}) and the task-level score ({engine_score:.1f}) differ by "
                                    f"{abs(prediction.score - engine_score):.0f} points. They measure different things: the model estimates the occupation "
                                    f"as a whole, the task score averages LLM ratings of its individual tasks."))
    return w


# Engine fallback reasons that are safe to show. Anything else (file paths, raw exception text such as
# "Model artifact not found at C:\\...") is replaced by a generic sentence so internals never reach the client.
_SAFE_REASON_PREFIXES = ("We couldn't identify", "Short input rejected", "Out-of-distribution input rejected", "Occupation title is empty",
                         "Insufficient occupational", "Eloundou ML exposure model applies only",
                         "Custom, task-based analysis", "Combined occupational text", "Cannot build occupation text")
_GENERIC_REASON = "the model is not available for this request"


def safe_reason(reason: str) -> str:
    return reason if reason.startswith(_SAFE_REASON_PREFIXES) else _GENERIC_REASON


def _native_score(raw: dict, meta: dict) -> tuple[ModelPrediction | None, ModelUnavailable | None, float | None]:
    """The updated engine runs the trained model itself. Its metadata says which score is the headline:
      score_source "ml_model"            -> overall_score IS the model score; task_based_score is the task-level one
      score_source "task_based_fallback" -> overall_score is the task-level score; fallback_reason says why the model was skipped
      score_source "unavailable"         -> no score at all (not enough information)
    Returns (prediction, fallback, engine_score)."""
    overall, task_based = raw.get("overall_score", meta.get("overall_score")), meta.get("task_based_score")
    src = meta.get("score_source")
    if src == "unavailable":
        return None, None, None
    if src == "ml_model" and overall is not None:
        return ModelPrediction(score=float(overall)), None, task_based
    reason = safe_reason(str(meta.get("fallback_reason") or ""))
    return None, ModelUnavailable("ENGINE_FALLBACK", reason), task_based if task_based is not None else overall


def read_model_typical_error(metrics_path) -> float | None:
    """Typical error (MAE, points on the 0-100 scale) of the trained model on held-out occupations, read from its own
    metrics.json so it is never hardcoded. None if the file is missing or not in the expected shape."""
    try:
        data = json.loads(Path(metrics_path).read_text(encoding="utf-8"))
        best = data["held_out_grouped_test"]["best_model"]
        mae = float((best.get("clipped_0_100") or best)["MAE"])
        return round(mae, 1) if mae == mae and mae >= 0 else None
    except Exception:                                   # noqa: BLE001  missing file, bad JSON, wrong keys
        return None


def build_analyze_response(raw: dict, prediction: ModelPrediction | None = None,
                           fallback: ModelUnavailable | None = None,
                           disagree_points: float = DEFAULT_DISAGREE_POINTS,
                           model_typical_error: float | None = None) -> AnalyzeResponse:
    """prediction set -> overall.source "model"; fallback set -> "engine_fallback"; neither -> "engine" (no model configured)."""
    res, meta = raw.get("resolution") or {}, raw.get("metadata") or {}
    tasks = [_task(r) for r in raw.get("analysis", [])]
    engine_score = raw.get("overall_score", meta.get("overall_score"))
    if "score_source" in meta:                                    # updated engine: it reports which score it used
        prediction, fallback, engine_score = _native_score(raw, meta)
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
    if prediction is not None:
        source, score = "model", min(100.0, max(0.0, float(prediction.score)))
        prediction = ModelPrediction(score=score)
    elif fallback is not None:
        source, score = "engine_fallback", engine_score
    else:
        source, score = "engine", engine_score
    if meta.get("score_source") == "unavailable":
        source, score = "engine_fallback", None
    overall = Overall(score=score, source=source, band=band_for(score, source, str(res.get("status"))))
    return AnalyzeResponse(
        occupation=build_resolution(res), overall=overall, engine_score=engine_score,
        model_score=prediction.score if prediction else None,
        model_typical_error=model_typical_error if prediction else None, evidence=evidence, tasks=tasks,
        skill_gap=_skill_gap(raw.get("skills", [])),
        related_careers=[Career(title=c.get("Career", ""), onet_code=c.get("Target_Code"), similarity=c.get("Similarity"),
                                reason=c.get("Reason")) for c in raw.get("careers", [])],
        learning_resources=[_resource(r) for r in raw.get("resources", [])],
        warnings=build_warnings(res, meta, tasks) + _model_warnings(prediction, fallback, engine_score, disagree_points, res.get("status")),
    )


# ---------- engine holder ----------
def _default_pipeline_factory(settings: Settings):
    """Builds the real engine. The engine derives every data/cache path from its own repo root (absolute paths),
    so the process working directory is never changed."""
    src = str(settings.engine_root / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from ai_job_analyzer.pipeline import JobEvolutionPipeline
    return JobEvolutionPipeline(init_rag=True)


class EngineService:
    def __init__(self, settings: Settings, pipeline: Any | None = None, scorer: ExposureScorer | None = None,
                 pipeline_factory: Callable[[Settings], Any] | None = None,
                 scorer_factory: Callable[[Any], ExposureScorer | None] | None = None):
        self.settings = settings
        self._pipeline = pipeline
        self._scorer = scorer
        self._pipeline_factory = pipeline_factory or _default_pipeline_factory
        self._scorer_factory = scorer_factory          # called with the loaded pipeline, e.g. to reuse its embedder
        self.state = "ready" if pipeline is not None else "idle"
        self.error: str | None = None
        self._lock = threading.Lock()      # the engine is not known to be thread-safe: one call at a time
        self._titles: TitleIndex | None = None
        self._titles_lock = threading.Lock()
        self._titles_failed = False
        self._mae: float | None = None
        self._mae_read = False
        self._engine_model_seen = False    # the engine's own ML model produced a score at least once

    def _official_title(self, code: str) -> str | None:
        """Official O*NET title for a code, from the engine's own table. None if not found."""
        try:
            df = self._pipeline.datasets.occupation_data
            rows = df.loc[df["O*NET-SOC Code"] == code, "Title"]
            return str(rows.iloc[0]) if len(rows) else None
        except Exception:                               # noqa: BLE001
            logger.exception("Could not look up the official title for %s", code)
            return None
        
    @property
    def ready(self) -> bool:
        return self.state == "ready"

    @property
    def model_loaded(self) -> bool:
        """True only if a scorer exists AND reports that its model really loaded."""
        est = getattr(self._pipeline, "ml_estimator", None) if self._pipeline is not None else None
        if est is not None and hasattr(est, "artifact"):
            return est.artifact is not None          # the engine's own loader: artifact is None when loading failed
        return self._engine_model_seen or (self._scorer is not None and bool(self._scorer.loaded))

    def _note_engine_model(self, meta: dict) -> None:
        """The updated engine loads and runs the trained model itself. It counts as loaded once it has really produced a score."""
        if meta.get("score_source") == "ml_model" and (meta.get("ml_exposure") or {}).get("available", True):
            self._engine_model_seen = True

    def start_background(self) -> None:
        self.state = "loading"
        threading.Thread(target=self._load, name="engine-loader", daemon=True).start()

    def _load(self) -> None:
        try:
            self._pipeline = self._pipeline_factory(self.settings)
            if self.settings.warmup:
                warm = self._pipeline.analyze(job_role="Plumber")  # triggers lazy loading so the first real request is fast
                self._note_engine_model(getattr(warm, "metadata", None) or {})
            self._load_scorer()
            self.state = "ready"
            logger.info("Engine ready: %s | model_loaded=%s", getattr(self._pipeline, "init_timings_s", {}), self.model_loaded)
        except Exception as e:                          # noqa: BLE001
            logger.exception("Engine failed to load")     # full details stay in the server log
            self.state, self.error = "failed", f"{type(e).__name__} (see the server log)"   # no paths or messages in /v1/health

    def _load_scorer(self) -> None:
        """A model that fails to load must never stop the API: it just stays unloaded and the engine scores."""
        if self._scorer is not None or self._scorer_factory is None:
            return
        try:
            self._scorer = self._scorer_factory(self._pipeline)
        except Exception:                               # noqa: BLE001
            logger.exception("Trained model failed to load; continuing with the engine score only")
            self._scorer = None

    def _pipe(self):
        if not self.ready:
            msg = "The analysis engine is still starting up. Try again shortly." if self.state in ("idle", "loading") \
                else "The analysis engine failed to start."
            raise ApiError(503, "ENGINE_NOT_READY", msg)
        return self._pipeline

    def health(self) -> Health:
        timings = getattr(self._pipeline, "init_timings_s", {}) if self._pipeline else {}
        return Health(status=self.state, engine_ready=self.ready, model_loaded=self.model_loaded,
                      error=self.error, init_timings_s=timings)

    def match(self, job_title: str) -> MatchResponse:
        p = self._pipe()
        with self._lock:
            return build_match_response(p.suggest_occupations(job_title))

    def _title_index(self) -> TitleIndex | None:
        """Built once from the engine's already-loaded title tables (read-only). None if they are unavailable."""
        if self._titles is not None or self._titles_failed:
            return self._titles
        with self._titles_lock:
            if self._titles is None and not self._titles_failed:
                try:
                    ds = self._pipeline.datasets
                    self._titles = TitleIndex(ds.occupation_data, ds.job_titles)
                except Exception:                           # noqa: BLE001
                    logger.exception("Could not build the autocomplete index; /v1/titles will return no suggestions")
                    self._titles_failed = True
        return self._titles

    def titles(self, q: str, limit: int = 5) -> TitlesResponse:
        """Autocomplete. Best-effort: empty list while the engine is starting or if the index is unavailable.
        Does not call the engine and does not take the engine lock, so it never waits for an analysis."""
        if self.state == "failed":
            raise ApiError(503, "ENGINE_NOT_READY", "The analysis engine failed to start.")
        if not self.ready:
            return TitlesResponse(suggestions=[])
        index = self._title_index()
        return TitlesResponse(suggestions=index.search(q, limit) if index else [])

    def _model_score(self, req: AnalyzeRequest, raw: dict) -> tuple[ModelPrediction | None, ModelUnavailable | None]:
        if "score_source" in (raw.get("metadata") or {}):
            return None, None                           # updated engine already scored with the model: use what it reports
        if self._scorer is None:
            return None, None                           # no model configured: plain engine response
        if not self._scorer.loaded:
            return None, ModelUnavailable(MODEL_NOT_LOADED)
        res = raw.get("resolution") or {}
        text = " ".join([req.job_title, req.description, *[str(t.get("Task") or "") for t in raw.get("analysis", [])]]).strip()
        try:
            return self._scorer.predict(onet_code=res.get("onet_code"), title=req.job_title, text=text), None
        except ModelUnavailable as e:
            return None, e
        except Exception:                               # noqa: BLE001  a model bug must not fail the whole analysis
            logger.exception("Model prediction failed; using the engine score")
            return None, ModelUnavailable(MODEL_ERROR)

    def analyze(self, req: AnalyzeRequest) -> AnalyzeResponse:
        p = self._pipe()
        with self._lock:
            result = p.analyze(job_role=req.job_title, job_description=req.description,
                               current_skills=", ".join(req.skills), confirmed_onet_code=req.confirmed_onet_code,
                               confirmed_onet_title=req.confirmed_onet_title, force_custom=req.force_custom)
        raw = to_raw(result)

        code = req.confirmed_onet_code
        if code and not req.force_custom:
            official = self._official_title(code)
            if official:
                res = raw.get("resolution") or {}
                res["onet_title"] = official
                raw["resolution"] = res

        self._note_engine_model(raw.get("metadata") or {})
        prediction, fallback = self._model_score(req, raw)
        return build_analyze_response(raw, prediction, fallback, self.settings.disagree_points, self._model_mae())

    def _model_mae(self) -> float | None:
        """Read once from the model's metrics.json (next to the artifact). Cached, including a failed read."""
        if not self._mae_read:
            est = getattr(self._pipeline, "ml_estimator", None)
            art = getattr(est, "artifact_path", None)
            folder = Path(art).parent if art else self.settings.engine_root / "artifacts" / "ml_exposure" / "eloundou_human_beta"
            self._mae, self._mae_read = read_model_typical_error(folder / "metrics.json"), True
        return self._mae
