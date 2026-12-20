"""The updated engine runs the trained model itself and reports which score it used (metadata.score_source).
Numbers below are the real Plumber result: ML score 2.47, task-based score 41.56."""
from types import SimpleNamespace

import pandas as pd
from fastapi.testclient import TestClient

from app.main import create_app
from app.service import EngineService
from app.settings import Settings, get_settings
from tests.test_api import GENERIC, META, TASK, FakePipeline

BODY = {"jobTitle": "Plumber", "confirmedOnetCode": "47-2152.00"}
LLM = {"signal_mode": "LLM", "overall_score": 41.56, "official_only_score": 41.56, "blended_score": 41.56}


class NativePipeline(FakePipeline):
    """Returns the metadata shape of the updated pipeline.py."""

    def __init__(self, overall, meta_extra, **kw):
        super().__init__(**kw)
        self._overall, self._meta = overall, {**META, **LLM, **meta_extra}

    def analyze(self, **kw):
        r = super().analyze(**kw)
        return SimpleNamespace(**{**r.__dict__, "overall_score": self._overall, "metadata": self._meta})


ML_OK = dict(score_source="ml_model", fallback_reason=None, task_based_score=41.56,
             ml_exposure={"available": True, "score": 2.47})


def post(pipe, body=BODY, **over):
    engine = EngineService(Settings(**{**get_settings().__dict__, **over}), pipeline=pipe)
    c = TestClient(create_app(engine, settings=get_settings()), raise_server_exceptions=False)
    return c, engine, c.post("/v1/analyze", json=body)


def codes(r):
    return {w["code"] for w in r.json()["warnings"]}


def test_ml_model_is_the_headline_and_task_score_is_kept_as_engine_score():
    _, _, r = post(NativePipeline(2.47, ML_OK))
    j = r.json()
    assert j["overall"] == {"score": 2.47, "source": "model", "band": "low"}     # 2.47 < 16 (model cut-off)
    assert j["modelScore"] == 2.47 and j["engineScore"] == 41.56
    assert "MODEL_FALLBACK" not in codes(r)


def test_model_vs_task_gap_is_not_flagged_by_default_because_they_measure_different_things():
    _, _, r = post(NativePipeline(2.47, ML_OK))
    assert "MODEL_ENGINE_DISAGREE" not in codes(r)                                # 39 points apart, still silent


def test_disagreement_note_is_opt_in_neutral_and_informational():
    _, _, r = post(NativePipeline(2.47, ML_OK), disagree_points=20)
    w = next(w for w in r.json()["warnings"] if w["code"] == "MODEL_ENGINE_DISAGREE")
    assert w["severity"] == "info" and "2.5" in w["message"] and "41.6" in w["message"] and "caution" not in w["message"]


def test_model_loaded_becomes_true_once_the_engine_scores_with_the_model():
    c, engine, _ = post(NativePipeline(2.47, ML_OK))
    assert engine.model_loaded is True and c.get("/v1/health").json()["modelLoaded"] is True


def test_warmup_run_marks_model_loaded():
    engine = EngineService(get_settings(), pipeline_factory=lambda s: NativePipeline(2.47, ML_OK))
    engine.state = "loading"
    engine._load()
    assert engine.state == "ready" and engine.model_loaded is True


def test_task_based_fallback_uses_engine_bands_and_explains_why():
    reason = "Short input rejected: input lacks task statements or a substantive description (>= 60 chars and >= 10 words) required for ML estimation."
    _, engine, r = post(NativePipeline(41.56, dict(score_source="task_based_fallback", fallback_reason=reason,
                                                   task_based_score=41.56, ml_exposure={"available": False, "reason": reason})))
    j = r.json()
    assert j["overall"]["source"] == "engine_fallback" and j["overall"]["score"] == 41.56 == j["engineScore"]
    assert j["modelScore"] is None
    w = next(w for w in j["warnings"] if w["code"] == "MODEL_FALLBACK")
    assert reason in w["message"] and w["severity"] == "medium"
    assert engine.model_loaded is False                                            # never produced a model score


def test_custom_role_fallback_is_informational_and_has_no_band():
    reason = "Eloundou ML exposure model applies only to matched US O*NET occupations; custom roles use task-based analysis."
    pipe = NativePipeline(33.0, dict(score_source="task_based_fallback", fallback_reason=reason, task_based_score=33.0),
                          resolution=GENERIC)
    _, _, r = post(pipe, {"jobTitle": "Drone light show choreographer", "forceCustom": True, "description": "Plans drone shows daily"})
    j = r.json()
    assert j["overall"]["band"] is None and j["overall"]["source"] == "engine_fallback"
    assert next(w for w in j["warnings"] if w["code"] == "MODEL_FALLBACK")["severity"] == "info"
    assert "NO_ONET_MATCH" in codes(r)


def test_insufficient_input_returns_no_score_instead_of_crashing():
    msg = "We couldn't identify this occupation in O*NET. Please provide a meaningful job description."
    pipe = NativePipeline(None, dict(status="insufficient_input", score_source="unavailable", fallback_reason=msg,
                                     task_based_score=None, official_only_score=None, blended_score=None,
                                     score_composition="unavailable", signal_mode=None), resolution=GENERIC, tasks=())
    pipe.tasks = ()
    _, _, r = post(pipe, {"jobTitle": "asdfgh"})
    j = r.status_code, r.json()
    assert j[0] == 200
    assert j[1]["overall"] == {"score": None, "source": "engine_fallback", "band": None}
    assert j[1]["engineScore"] is None and j[1]["tasks"] == []
    w = next(w for w in j[1]["warnings"] if w["code"] == "INSUFFICIENT_INPUT")
    assert w["severity"] == "high" and "meaningful job description" in w["message"]
    assert "MODEL_FALLBACK" not in codes(r)


def test_legacy_engine_without_score_source_still_works():
    r = TestClient(create_app(EngineService(get_settings(), pipeline=FakePipeline()), settings=get_settings())).post("/v1/analyze", json=BODY).json()
    assert r["overall"]["source"] == "engine" and r["overall"]["score"] == 28.17


# ---------- modelLoaded straight from the engine's estimator ----------
def health_of(pipe):
    return TestClient(create_app(EngineService(get_settings(), pipeline=pipe), settings=get_settings())).get("/v1/health").json()


def test_model_loaded_reads_the_estimator_artifact_before_any_analysis():
    ok = NativePipeline(2.47, ML_OK)
    ok.ml_estimator = SimpleNamespace(artifact={"model": object()}, load_error=None)
    bad = NativePipeline(41.56, ML_OK)
    bad.ml_estimator = SimpleNamespace(artifact=None, load_error="Model artifact not found at C:\\Users\\x\\model.joblib")
    assert health_of(ok)["modelLoaded"] is True
    assert health_of(bad)["modelLoaded"] is False
    assert "C:" not in str(health_of(bad))                  # the load error (with its file path) is never exposed


# ---------- engine reasons never leak paths or exception text ----------
def test_unsafe_fallback_reasons_are_replaced_by_a_generic_sentence():
    for leaky in ("Model artifact not found at C:\\Users\\shobi\\repo\\model_full_refit.joblib",
                  "Embedding generation failed: CUDA error at /opt/venv/lib/x.py",
                  "Failed to load model artifact: No module named 'sklearn'"):
        pipe = NativePipeline(41.56, dict(score_source="task_based_fallback", fallback_reason=leaky, task_based_score=41.56))
        _, _, r = post(pipe)
        msg = next(w for w in r.json()["warnings"] if w["code"] == "MODEL_FALLBACK")["message"]
        assert "C:\\" not in r.text and "/opt" not in r.text and "sklearn" not in r.text and "CUDA" not in r.text
        assert "not available for this request" in msg


def test_known_safe_reasons_pass_through_unchanged():
    ood = "Out-of-distribution input rejected: max cosine similarity (0.412) to training occupations is below the boundary (0.5)."
    _, _, r = post(NativePipeline(41.56, dict(score_source="task_based_fallback", fallback_reason=ood, task_based_score=41.56)))
    assert ood in next(w for w in r.json()["warnings"] if w["code"] == "MODEL_FALLBACK")["message"]


# ---------- modelTypicalError comes from the model's own metrics.json ----------
import json
from app.service import read_model_typical_error

METRICS = {"held_out_grouped_test": {"best_model": {"MAE": 7.7178, "clipped_0_100": {"MAE": 7.6819}}}}


def with_metrics(tmp_path, content):
    if content is not None:
        (tmp_path / "metrics.json").write_text(content, encoding="utf-8")
    pipe = NativePipeline(2.47, ML_OK)
    pipe.ml_estimator = SimpleNamespace(artifact={"model": object()}, artifact_path=tmp_path / "model_full_refit.joblib")
    return post(pipe)[2].json()


def test_typical_error_is_read_from_metrics_json(tmp_path):
    j = with_metrics(tmp_path, json.dumps(METRICS))
    assert j["overall"]["source"] == "model" and j["modelTypicalError"] == 7.7


def test_typical_error_is_null_when_metrics_missing_or_malformed(tmp_path):
    assert with_metrics(tmp_path, None)["modelTypicalError"] is None
    assert with_metrics(tmp_path, "not json {")["modelTypicalError"] is None
    assert with_metrics(tmp_path, json.dumps({"held_out_grouped_test": {}}))["modelTypicalError"] is None
    assert read_model_typical_error(tmp_path / "nope.json") is None


def test_typical_error_is_null_when_the_model_did_not_score(tmp_path):
    (tmp_path / "metrics.json").write_text(json.dumps(METRICS), encoding="utf-8")
    pipe = NativePipeline(41.56, dict(score_source="task_based_fallback", fallback_reason="Short input rejected: x", task_based_score=41.56))
    pipe.ml_estimator = SimpleNamespace(artifact={"model": object()}, artifact_path=tmp_path / "model_full_refit.joblib")
    j = post(pipe)[2].json()
    assert j["overall"]["source"] == "engine_fallback" and j["modelTypicalError"] is None
