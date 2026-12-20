"""ML-primary scoring, engine fallback, calibrated bands, no-chdir loading and the bounded runner.
The trained model is represented by a fake scorer: the real loader is not part of this PR."""
import asyncio
import json
import os
import threading
import time

import pytest
from fastapi.testclient import TestClient

from app.bands import _PATH, band_for, low_match_cutoff
from app.errors import ApiError
from app.main import create_app
from app.ml import (MODEL_ERROR, MODEL_NOT_LOADED, OUT_OF_DISTRIBUTION, TEXT_TOO_SHORT, ModelPrediction,
                    ModelUnavailable)
from app.runner import JobRunner
from app.service import EngineService, build_analyze_response
from app.settings import Settings, get_settings
from tests.test_api import GENERIC, MATCHED, META, TASK, FakePipeline

BODY = {"jobTitle": "Plumber", "confirmedOnetCode": "47-2152.00"}      # engine score for this fake is 28.17


class FakeScorer:
    def __init__(self, score=55.0, loaded=True, raises=None):
        self.score, self._loaded, self.raises, self.calls = score, loaded, raises, []

    @property
    def loaded(self):
        return self._loaded

    def predict(self, *, onet_code, title, text):
        self.calls.append({"onet_code": onet_code, "title": title, "text": text})
        if self.raises:
            raise self.raises
        return ModelPrediction(score=self.score)


def analyze(scorer, body=BODY, pipe=None, **settings_over):
    s = Settings(**{**get_settings().__dict__, **settings_over})
    c = TestClient(create_app(EngineService(s, pipeline=pipe or FakePipeline(), scorer=scorer)),
                   raise_server_exceptions=False)
    return c.post("/v1/analyze", json=body)


def codes(r):
    return {w["code"] for w in r.json()["warnings"]}


# ---------- 1. score source ----------
def test_no_model_configured_is_plain_engine():
    r = analyze(None).json()
    assert r["overall"]["source"] == "engine" and r["modelScore"] is None


def test_ml_primary_score_is_identified_as_model():
    scorer = FakeScorer(score=50.0)
    r = analyze(scorer).json()
    assert r["overall"]["source"] == "model" and r["overall"]["score"] == 50.0
    assert r["engineScore"] == 28.17 and r["modelScore"] == 50.0           # engine score is kept for comparison
    assert r["overall"]["band"] == "high"                                   # banded with the MODEL cut-offs (50 >= 41.2)
    assert "MODEL_FALLBACK" not in {w["code"] for w in r["warnings"]}


def test_scorer_receives_occupation_code_and_task_text():
    scorer = FakeScorer()
    analyze(scorer, {**BODY, "description": "Fits pipes in homes"})
    call = scorer.calls[0]
    assert call["onet_code"] == "47-2152.00" and "Fits pipes in homes" in call["text"] and TASK["Task"] in call["text"]


def test_model_score_is_clamped_to_0_100():
    assert analyze(FakeScorer(score=140.0)).json()["overall"]["score"] == 100.0


# ---------- 6. task-based (engine) fallback ----------
@pytest.mark.parametrize("reason", [TEXT_TOO_SHORT, OUT_OF_DISTRIBUTION])
def test_model_unavailable_falls_back_to_engine_score(reason):
    r = analyze(FakeScorer(raises=ModelUnavailable(reason))).json()
    assert r["overall"]["source"] == "engine_fallback" and r["overall"]["score"] == 28.17 == r["engineScore"]
    assert r["modelScore"] is None and r["overall"]["band"] == "low"       # banded with the ENGINE cut-offs
    w = next(w for w in r["warnings"] if w["code"] == "MODEL_FALLBACK")
    assert reason in w["message"]


def test_unloaded_model_falls_back_without_calling_predict():
    scorer = FakeScorer(loaded=False)
    r = analyze(scorer).json()
    assert r["overall"]["source"] == "engine_fallback" and scorer.calls == []
    assert MODEL_NOT_LOADED in next(w for w in r["warnings"] if w["code"] == "MODEL_FALLBACK")["message"]


def test_unexpected_model_error_does_not_fail_the_request():
    r = analyze(FakeScorer(raises=RuntimeError("boom /secret/path")))
    assert r.status_code == 200 and "secret" not in r.text
    assert r.json()["overall"]["source"] == "engine_fallback" and MODEL_ERROR in r.text


def test_large_model_engine_disagreement_adds_caution():
    assert "MODEL_ENGINE_DISAGREE" not in codes(analyze(FakeScorer(score=80.0)))                        # off by default
    assert "MODEL_ENGINE_DISAGREE" in codes(analyze(FakeScorer(score=80.0), disagree_points=20))        # 51.8 apart
    assert "MODEL_ENGINE_DISAGREE" not in codes(analyze(FakeScorer(score=35.0), disagree_points=20))    # 6.8 apart


def test_generic_match_never_gets_a_band_even_from_the_model():
    raw = {"resolution": GENERIC, "metadata": {}, "analysis": [], "skills": [], "careers": [], "resources": [],
           "overall_score": 30.0}
    assert build_analyze_response(raw, ModelPrediction(60.0)).overall.band is None


# ---------- 2. modelLoaded reflects reality ----------
def health(engine):
    return TestClient(create_app(engine)).get("/v1/health").json()


def test_model_loaded_false_without_scorer_and_with_unloaded_scorer():
    assert health(EngineService(get_settings(), pipeline=FakePipeline()))["modelLoaded"] is False
    assert health(EngineService(get_settings(), pipeline=FakePipeline(), scorer=FakeScorer(loaded=False)))["modelLoaded"] is False


def test_model_loaded_true_only_when_scorer_reports_loaded():
    assert health(EngineService(get_settings(), pipeline=FakePipeline(), scorer=FakeScorer()))["modelLoaded"] is True


def load_in_foreground(engine):
    engine.state = "loading"
    engine._load()
    return engine


def test_failed_model_load_keeps_api_up_and_model_unloaded():
    def broken(_pipeline):
        raise FileNotFoundError("model.joblib")
    e = load_in_foreground(EngineService(get_settings(), pipeline_factory=lambda s: FakePipeline(), scorer_factory=broken))
    assert e.state == "ready" and e.model_loaded is False
    assert health(e)["modelLoaded"] is False


def test_successful_scorer_factory_marks_model_loaded():
    e = load_in_foreground(EngineService(get_settings(), pipeline_factory=lambda s: FakePipeline(),
                                         scorer_factory=lambda pipeline: FakeScorer()))
    assert e.state == "ready" and e.model_loaded is True


# ---------- 3. no os.chdir ----------
def test_engine_load_does_not_change_working_directory():
    before = os.getcwd()
    load_in_foreground(EngineService(get_settings(), pipeline_factory=lambda s: FakePipeline()))
    assert os.getcwd() == before


def test_engine_load_failure_is_reported_not_raised():
    def boom(_s):
        raise RuntimeError("no data")
    e = load_in_foreground(EngineService(get_settings(), pipeline_factory=boom))
    assert e.state == "failed" and "RuntimeError" in e.error and "no data" not in e.error   # type only; details stay in the log


# ---------- 5. calibrated thresholds ----------
def test_band_boundaries_use_per_source_cutoffs():
    assert [band_for(s, "engine", "matched") for s in (29.9, 30.0, 37.4, 37.5)] == ["low", "moderate", "moderate", "high"]
    assert [band_for(s, "model", "matched") for s in (15.9, 16.0, 41.1, 41.2)] == ["low", "moderate", "moderate", "high"]
    assert band_for(None, "engine", "matched") is None and band_for(50, "engine", "generic") is None


def test_threshold_file_is_ordered_and_documents_provenance():
    cfg = json.loads(_PATH.read_text())
    for src in ("engine", "model"):
        b = cfg["bands"][src]
        assert 0 <= b["low_below"] < b["high_from"] <= 100 and b["method"] and b["n"] > 0
    assert 0 < cfg["match"]["low_confidence_below"] < 1 and cfg["match"]["method"]


def test_weak_but_plausible_looking_match_is_now_flagged():
    # "Prompt engineer" -> Petroleum Engineers scored 0.633: above the old 0.60 cutoff, below the calibrated one.
    assert low_match_cutoff() == 0.65
    weak = {**MATCHED, "match_score": 0.633, "onet_title": "Petroleum Engineers"}
    assert "LOW_CONFIDENCE_MATCH" in codes(analyze(None, {"jobTitle": "Prompt engineer"}, FakePipeline(resolution=weak)))
    assert "LOW_CONFIDENCE_MATCH" not in codes(analyze(None, BODY))        # Plumber, 0.86


# ---------- 4. bounded runner ----------
def run(coro):
    return asyncio.run(coro)


def test_timeout_returns_504_and_the_running_call_keeps_its_slot_until_it_finishes():
    async def go():
        r, gate = JobRunner(timeout_s=0.1, max_pending=1), threading.Event()
        with pytest.raises(ApiError) as e:
            await r.run(gate.wait, 5)
        assert e.value.status == 504 and e.value.code == "TIMEOUT" and r.abandoned == 1
        with pytest.raises(ApiError) as busy:                  # the stuck call still counts as load: no pile-up
            await r.run(lambda: 1)
        assert busy.value.status == 503 and busy.value.code == "BUSY"
        gate.set()
        await asyncio.sleep(0.2)
        assert await r.run(lambda: "ok") == "ok"               # slot freed once the thread really finished
        r.shutdown()
    run(go())


def test_job_that_times_out_while_queued_never_runs():
    async def go():
        r, gate, ran = JobRunner(timeout_s=0.1, max_pending=2), threading.Event(), []
        with pytest.raises(ApiError):
            await r.run(gate.wait, 5)                          # occupies the single worker
        with pytest.raises(ApiError) as e:
            await r.run(ran.append, "second")                  # queued behind it, times out before starting
        assert e.value.code == "TIMEOUT"
        gate.set()
        await asyncio.sleep(0.2)
        assert ran == []                                       # abandoned work was not executed later
        assert await r.run(lambda: "ok") == "ok"               # and its slot was released
        r.shutdown()
    run(go())


def test_client_disconnect_abandons_queued_job():
    async def go():
        r, gate, ran = JobRunner(timeout_s=5, max_pending=2), threading.Event(), []
        first = asyncio.create_task(r.run(gate.wait, 5))
        await asyncio.sleep(0.05)
        second = asyncio.create_task(r.run(ran.append, "x"))
        await asyncio.sleep(0.05)
        second.cancel()
        with pytest.raises(asyncio.CancelledError):
            await second
        gate.set()
        await first
        await asyncio.sleep(0.1)
        assert ran == [] and r.abandoned == 1
        r.shutdown()
    run(go())


def test_errors_inside_a_job_propagate_and_free_the_slot():
    async def go():
        r = JobRunner(timeout_s=1, max_pending=1)
        with pytest.raises(ZeroDivisionError):
            await r.run(lambda: 1 / 0)
        await asyncio.sleep(0.05)
        assert await r.run(lambda: 2) == 2
        r.shutdown()
    run(go())


class BusyRunner:
    async def run(self, fn, *args):
        raise ApiError(503, "BUSY", "busy")

    def shutdown(self):
        pass


def test_busy_server_returns_503_for_analyze_but_autocomplete_still_answers():
    c = TestClient(create_app(EngineService(get_settings(), pipeline=FakePipeline()), runner=BusyRunner()))
    r = c.post("/v1/analyze", json=BODY)
    assert r.status_code == 503 and r.json()["error"]["code"] == "BUSY"
    assert c.get("/v1/titles", params={"q": "plum"}).json()["suggestions"][0]["onetCode"] == "47-2152.00"   # not queued behind the engine


def test_real_runner_timeout_maps_to_504_through_the_api():
    class Slow(FakePipeline):
        def analyze(self, **kw):
            time.sleep(0.5)
            return super().analyze(**kw)
    runner = JobRunner(timeout_s=0.1, max_pending=2)
    c = TestClient(create_app(EngineService(get_settings(), pipeline=Slow()), runner=runner))
    r = c.post("/v1/analyze", json=BODY)
    assert r.status_code == 504 and r.json()["error"]["code"] == "TIMEOUT"
    time.sleep(0.6)
