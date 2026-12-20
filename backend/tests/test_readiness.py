"""Engine readiness: idle, loading, ready, failed. `ready` must be a real bool (a @property), never a bound method."""
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.service import EngineService
from app.settings import get_settings
from tests.test_api import FakePipeline


def make(state):
    engine = EngineService(get_settings(), pipeline=FakePipeline() if state == "ready" else None)
    if state in ("loading", "failed"):
        engine.state = state
        engine.error = "RuntimeError (see the server log)" if state == "failed" else None
    return engine, TestClient(create_app(engine, settings=get_settings()), raise_server_exceptions=False)


@pytest.mark.parametrize("state,ready", [("idle", False), ("loading", False), ("ready", True), ("failed", False)])
def test_ready_is_a_bool_matching_the_state(state, ready):
    engine, _ = make(state)
    assert engine.state == state
    assert engine.ready is ready and isinstance(engine.ready, bool)          # not a method object


@pytest.mark.parametrize("state,ready", [("idle", False), ("loading", False), ("ready", True), ("failed", False)])
def test_health_reports_each_state(state, ready):
    _, c = make(state)
    h = c.get("/v1/health").json()
    assert h["status"] == state and h["engineReady"] is ready
    assert (h["error"] is not None) == (state == "failed")


@pytest.mark.parametrize("state", ["idle", "loading", "failed"])
def test_analysis_endpoints_refuse_when_not_ready(state):
    _, c = make(state)
    for r in (c.post("/v1/match", json={"jobTitle": "Plumber"}),
              c.post("/v1/analyze", json={"jobTitle": "Plumber"})):
        assert r.status_code == 503 and r.json()["error"]["code"] == "ENGINE_NOT_READY"
    msg = c.post("/v1/match", json={"jobTitle": "Plumber"}).json()["error"]["message"]
    assert ("failed to start" in msg) == (state == "failed") and ("starting up" in msg) == (state != "failed")


def test_analysis_endpoints_work_when_ready():
    _, c = make("ready")
    assert c.post("/v1/match", json={"jobTitle": "Plumber"}).status_code == 200


def test_state_transitions_through_the_real_loader():
    engine = EngineService(get_settings(), pipeline_factory=lambda s: FakePipeline())
    assert engine.state == "idle" and engine.ready is False
    engine.state = "loading"
    assert engine.ready is False
    engine._load()
    assert engine.state == "ready" and engine.ready is True


def test_failed_load_is_reported_without_leaking_the_error_text():
    def broken(_settings):
        raise FileNotFoundError("C:\\Users\\shobi\\private\\data\\occupation_data.txt")
    engine = EngineService(get_settings(), pipeline_factory=broken)
    engine.state = "loading"
    engine._load()
    assert engine.state == "failed" and engine.ready is False
    h = TestClient(create_app(engine, settings=get_settings())).get("/v1/health").json()
    assert h["status"] == "failed" and "FileNotFoundError" in h["error"]
    assert "C:" not in str(h) and "private" not in str(h)