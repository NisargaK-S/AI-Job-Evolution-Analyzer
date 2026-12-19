"""Autocomplete, rate limiting, Groq-down / forced-custom behaviour, concurrency and log hygiene."""
import logging
import threading
import time
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.ratelimit import RateLimiter, client_key
from app.runner import JobRunner
from app.service import EngineService
from app.settings import Settings, get_settings
from app.titles import TitleIndex
from tests.test_api import ALIASES, GENERIC, META, OCCUPATIONS, FakePipeline

BODY = {"jobTitle": "Plumber", "confirmedOnetCode": "47-2152.00"}


def settings(**over) -> Settings:
    return Settings(**{**get_settings().__dict__, **over})


def make_client(pipe=None, runner=None, **over):
    s = settings(**over)
    engine = EngineService(s, pipeline=pipe or FakePipeline())
    return TestClient(create_app(engine, runner, s), raise_server_exceptions=False), engine


# ---------- autocomplete ----------
def titles(q, **kw):
    c, _ = make_client(**kw)
    return c.get("/v1/titles", params={"q": q})


def test_plum_returns_plumbers_not_marketing():
    names = [s["onetTitle"] for s in titles("plum").json()["suggestions"]]
    assert names == ["Plumbers, Pipefitters, and Steamfitters"]


def test_alias_prefix_reports_the_alias_and_its_occupation():
    s = titles("pipe f").json()["suggestions"][0]
    assert s["onetCode"] == "47-2152.00" and s["matchedAlias"] == "Pipe Fitter" and s["similarityScore"] is None


def test_prefix_ranks_before_word_start_before_substring():
    idx = TitleIndex(OCCUPATIONS, ALIASES)
    # "man": "Marketing Managers" (word start) vs "Analytics Manager" alias (word start) -> both occupation 11-2021, deduplicated
    by_code = [c.onet_code for c in idx.search("man")]
    assert by_code.count("11-2021.00") == 1
    # "ing" is only a substring ("Plumbing", "Marketing")
    assert {c.match_type for c in idx.search("ing")} == {"Contains"}
    # an occupation-title prefix beats an alias word match: "data" -> Data Scientists (title prefix) before others
    first = idx.search("data")[0]
    assert first.onet_code == "15-2051.00" and first.match_type == "Occupation title starts with"


def test_results_are_deduplicated_and_limited():
    many = pd.DataFrame({"Job Title": [f"Plumber {i}" for i in range(20)], "O*NET-SOC Code": ["47-2152.00"] * 20})
    assert len(TitleIndex(OCCUPATIONS, many).search("plum")) == 1                  # one entry per occupation
    codes = pd.DataFrame({"O*NET-SOC Code": [f"11-{i:04d}.00" for i in range(30)], "Title": [f"Plumber type {i}" for i in range(30)]})
    assert len(TitleIndex(codes, many.iloc[0:0]).search("plum", limit=5)) == 5


def test_ignores_case_and_punctuation():
    idx = TitleIndex(OCCUPATIONS, ALIASES)
    assert idx.search("PIPEFITTERS!")[0].onet_code == "47-2152.00"


def test_no_match_returns_empty_list_not_a_guess():
    assert titles("zzzzqq").json() == {"suggestions": []}


def test_short_query_is_rejected():
    r = titles("p")
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_INPUT"


def test_titles_does_not_wait_for_a_running_analysis():
    gate = threading.Event()

    class Slow(FakePipeline):
        def analyze(self, **kw):
            gate.wait(5)
            return super().analyze(**kw)

    c, _ = make_client(Slow(), JobRunner(30, 2))
    t = threading.Thread(target=lambda: c.post("/v1/analyze", json=BODY), daemon=True)
    t.start()
    time.sleep(0.3)                                             # analysis is now running and holds the engine lock
    t0 = time.time()
    r = c.get("/v1/titles", params={"q": "plum"})
    assert r.status_code == 200 and r.json()["suggestions"] and time.time() - t0 < 1.0
    gate.set()
    t.join(5)


def test_titles_empty_while_loading_and_503_when_failed():
    engine = EngineService(get_settings())                      # never started: idle
    c = TestClient(create_app(engine))
    assert c.get("/v1/titles", params={"q": "plum"}).json() == {"suggestions": []}
    engine.state, engine.error = "failed", "boom"
    r = c.get("/v1/titles", params={"q": "plum"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "ENGINE_NOT_READY"


def test_titles_survives_missing_datasets():
    pipe = FakePipeline()
    pipe.datasets = SimpleNamespace()                           # engine without the expected tables
    r = titles("plum", pipe=pipe)
    assert r.status_code == 200 and r.json() == {"suggestions": []}


# ---------- rate limiting ----------
class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def test_limiter_blocks_after_limit_and_recovers_after_window():
    clk = Clock()
    rl = RateLimiter(3, 60, clock=clk)
    assert [rl.check("a") for _ in range(3)] == [None, None, None]
    wait = rl.check("a")
    assert wait is not None and 1 <= wait <= 60
    assert rl.check("b") is None                                # another client is unaffected
    clk.t += 61
    assert rl.check("a") is None


def test_limiter_zero_disables_and_prunes_old_keys():
    assert all(RateLimiter(0).check("a") is None for _ in range(100))
    clk = Clock()
    rl = RateLimiter(1, 60, clock=clk)
    for i in range(10_050):
        rl.check(str(i))
    clk.t += 120
    rl.check("fresh")
    assert len(rl._hits) < 10_050


def test_analyze_rate_limited_returns_429_with_retry_after():
    c, _ = make_client(rate_limit_heavy=2)
    assert [c.post("/v1/analyze", json=BODY).status_code for _ in range(2)] == [200, 200]
    r = c.post("/v1/analyze", json=BODY)
    assert r.status_code == 429 and r.json()["error"]["code"] == "RATE_LIMITED"
    assert int(r.headers["retry-after"]) >= 1


def test_match_and_analyze_share_a_bucket_but_titles_and_health_do_not():
    c, _ = make_client(rate_limit_heavy=2, rate_limit_titles=50)
    assert c.post("/v1/match", json={"jobTitle": "Plumber"}).status_code == 200
    assert c.post("/v1/analyze", json=BODY).status_code == 200
    assert c.post("/v1/match", json={"jobTitle": "Plumber"}).status_code == 429
    assert c.get("/v1/titles", params={"q": "plum"}).status_code == 200
    assert c.get("/v1/health").status_code == 200


def test_titles_has_its_own_limit():
    c, _ = make_client(rate_limit_titles=3)
    assert [c.get("/v1/titles", params={"q": "plum"}).status_code for _ in range(4)] == [200, 200, 200, 429]


def test_proxy_header_only_trusted_when_enabled():
    c, _ = make_client(rate_limit_heavy=1, trust_proxy=True)
    h = lambda ip: {"X-Forwarded-For": f"{ip}, 10.0.0.1"}
    assert c.post("/v1/analyze", json=BODY, headers=h("1.1.1.1")).status_code == 200
    assert c.post("/v1/analyze", json=BODY, headers=h("2.2.2.2")).status_code == 200      # different client
    assert c.post("/v1/analyze", json=BODY, headers=h("1.1.1.1")).status_code == 429
    c2, _ = make_client(rate_limit_heavy=1, trust_proxy=False)
    assert c2.post("/v1/analyze", json=BODY, headers=h("1.1.1.1")).status_code == 200
    assert c2.post("/v1/analyze", json=BODY, headers=h("2.2.2.2")).status_code == 429     # header ignored: same socket client


def test_client_key_falls_back_without_client():
    req = SimpleNamespace(headers={}, client=None)
    assert client_key(req, False) == "unknown"


# ---------- Groq unavailable / forced custom ----------
def test_groq_down_engine_falls_back_and_api_says_so():
    c, _ = make_client(FakePipeline())                          # META.signal_mode == "Deterministic fallback"
    r = c.post("/v1/analyze", json=BODY).json()
    w = [x for x in r["warnings"] if x["code"] == "HEURISTIC_SCORING"]
    assert w and w[0]["severity"] == "medium" and r["evidence"]["signalMode"] == "Deterministic fallback"
    assert r["overall"]["score"] == 28.17                       # still a valid answer, not an error


def test_llm_scoring_has_no_heuristic_warning(monkeypatch):
    import tests.test_api as t
    monkeypatch.setitem(t.META, "signal_mode", "LLM")
    r = make_client(FakePipeline())[0].post("/v1/analyze", json=BODY).json()
    assert "HEURISTIC_SCORING" not in {w["code"] for w in r["warnings"]}


def test_force_custom_is_passed_to_the_engine_and_flagged_generic():
    pipe = FakePipeline(resolution={**GENERIC, "input_title": "Drone light show choreographer"})
    c, _ = make_client(pipe)
    r = c.post("/v1/analyze", json={"jobTitle": "Drone light show choreographer", "forceCustom": True}).json()
    assert pipe.last_kwargs["force_custom"] is True and pipe.last_kwargs["confirmed_onet_code"] is None
    assert r["overall"]["band"] is None and "NO_ONET_MATCH" in {w["code"] for w in r["warnings"]}


def test_force_custom_defaults_to_false():
    pipe = FakePipeline()
    make_client(pipe)[0].post("/v1/analyze", json=BODY)
    assert pipe.last_kwargs["force_custom"] is False


# ---------- concurrency ----------
def test_concurrent_requests_are_serialised_and_overflow_gets_busy():
    state = {"now": 0, "max": 0}
    lock = threading.Lock()

    class Tracking(FakePipeline):
        def analyze(self, **kw):
            with lock:
                state["now"] += 1
                state["max"] = max(state["max"], state["now"])
            time.sleep(0.4)
            with lock:
                state["now"] -= 1
            return super().analyze(**kw)

    c, _ = make_client(Tracking(), JobRunner(30, 2), rate_limit_heavy=0)
    out = []
    ts = [threading.Thread(target=lambda: out.append(c.post("/v1/analyze", json=BODY))) for _ in range(6)]
    [t.start() for t in ts]
    [t.join(20) for t in ts]
    statuses = sorted(r.status_code for r in out)
    assert len(out) == 6 and set(statuses) <= {200, 503}
    assert statuses.count(200) >= 1 and statuses.count(503) >= 1          # some admitted, overflow rejected
    assert all(r.json()["error"]["code"] == "BUSY" for r in out if r.status_code == 503)
    assert state["max"] == 1                                              # the engine never ran two analyses at once


def test_server_recovers_after_a_burst():
    c, _ = make_client(FakePipeline(), JobRunner(30, 2), rate_limit_heavy=0)
    assert [c.post("/v1/analyze", json=BODY).status_code for _ in range(5)] == [200] * 5


# ---------- logs never contain user input ----------
SECRET_TITLE = "Zebra wrangler Q9X7"
SECRET_TEXT = "my private description 8812"


def test_no_user_input_in_logs_on_success_and_errors(caplog):
    class Boom(FakePipeline):
        def analyze(self, **kw):
            raise RuntimeError("engine exploded")

    caplog.set_level(logging.DEBUG)
    body = {"jobTitle": SECRET_TITLE, "description": SECRET_TEXT, "skills": ["secretskill77"]}
    ok, _ = make_client(FakePipeline(), rate_limit_heavy=1)
    ok.post("/v1/analyze", json=body)
    ok.post("/v1/analyze", json=body)                                     # 429 path
    ok.post("/v1/match", json={"jobTitle": SECRET_TITLE})
    bad, _ = make_client(Boom())
    bad.post("/v1/analyze", json=body)                                    # 500 path, traceback logged
    bad.post("/v1/analyze", json={"jobTitle": SECRET_TITLE, "confirmedOnetCode": "bad"})   # 422 path
    ok.get("/v1/titles", params={"q": SECRET_TITLE})
    ours = [r for r in caplog.records if r.name.split(".")[0] in {"api", "runner", "service", "ratelimit", "app"}]
    assert ours, "expected the app to log something (the 500 and 429 paths)"
    text = "\n".join(r.getMessage() + str(r.exc_text or "") for r in ours)
    for secret in (SECRET_TITLE, SECRET_TEXT, "secretskill77"):
        assert secret not in text


def test_error_bodies_never_leak_paths_or_input():
    class Boom(FakePipeline):
        def analyze(self, **kw):
            raise RuntimeError(f"cannot open C:\\secret\\{kw['job_role']}")

    c, _ = make_client(Boom())
    r = c.post("/v1/analyze", json={"jobTitle": SECRET_TITLE})
    assert r.status_code == 500 and "secret" not in r.text and SECRET_TITLE not in r.text
