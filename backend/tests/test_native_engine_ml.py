"""The updated engine runs the trained model itself and reports which score it used (metadata.score_source).
Numbers below are the real Plumber result: ML score 2.47, task-based score 41.56."""
from types import SimpleNamespace

import pandas as pd
from fastapi.testclient import TestClient

from app.main import create_app
from app.service import EngineService
from app.settings import get_settings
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
    engine = EngineService(get_settings(), pipeline=pipe)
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


def test_big_model_vs_task_gap_is_flagged():
    _, _, r = post(NativePipeline(2.47, ML_OK))
    assert "MODEL_ENGINE_DISAGREE" in codes(r)                                    # 39 points apart


def test_model_loaded_becomes_true_once_the_engine_scores_with_the_model():
    c, engine, _ = post(NativePipeline(2.47, ML_OK))
    assert engine.model_loaded is True and c.get("/v1/health").json()["modelLoaded"] is True


def test_warmup_run_marks_model_loaded():
    engine = EngineService(get_settings(), pipeline_factory=lambda s: NativePipeline(2.47, ML_OK))
    engine.state = "loading"
    engine._load()
    assert engine.state == "ready" and engine.model_loaded is True


def test_task_based_fallback_uses_engine_bands_and_explains_why():
    reason = "Input too short for the ML model."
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
