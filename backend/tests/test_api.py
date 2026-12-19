"""API tests using a fake pipeline built from the REAL column names/values seen in the engine's sample output."""
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.service import EngineService, build_analyze_response, to_raw
from app.settings import get_settings

TASK = {"Task ID": 23474, "Task": "Locate and mark the position of pipe installations.", "Importance": 4.14,
        "Relevance": 99.79, "Frequency": 5.2982, "Task_Priority": 0.9766, "Ratings_Source": "O*NET task_ratings.csv",
        "Task_Provenance": "O*NET Official Task", "tool_coverage": 3.0, "trend_momentum": 3.0, "judgment_reliance": 3.0,
        "rationale": "Offline heuristic", "Signal_Status": "Fallback", "Evidence_Dimensions": "measurement",
        "Classification_Provenance": "Offline Heuristic Classification", "Automation_Potential": 3.0,
        "Human_Dependency": 3.0, "Exposure_Score": 50.0, "Classification": "AI-augmented", "Included_In_Aggregate": True,
        "Score_Status": "Heuristic fallback", "Exposure_Rank": 1.0}
TASK_BAD = {**TASK, "Task ID": 2, "Exposure_Score": float("nan"), "Classification": "Insufficient evidence",
            "Included_In_Aggregate": False, "Score_Status": "Insufficient evidence", "Signal_Status": "Insufficient evidence"}
SKILL = {"Skill": "AEC Design Group CADPIPE", "Category": "Technical Skills & Software", "Priority": "Unclassified",
         "Source": "O*NET software_skills.csv (31.0)", "Best_User_Match": "\u2014", "Similarity": 0.0,
         "Status": "Not provided", "Reason": "No current skills supplied."}
SKILL_HAVE = {**SKILL, "Skill": "Python", "Status": "Have", "Best_User_Match": "python", "Similarity": 0.99}
CAREER = {"Source_Code": "47-2152.00", "Target_Code": "49-9012.00", "Career": "Control and Valve Installers",
          "Similarity": 0.626, "Reason": "O*NET profile embedding similarity."}
RESOURCE = {"skill": "Building and Construction", "status": "Not provided", "why_it_matters": "Core knowledge area.",
            "mode": "suggested_profile", "title": "Coursera search: Building", "url": "https://www.coursera.org/search?query=x",
            "provider": "Coursera (Search link)", "description": "Search Coursera.", "verified": "false"}
META = {"role": "Plumber", "match_status": "ambiguous", "onet_title": "Plumbers, Pipefitters, and Steamfitters",
        "onet_code": "47-2152.00", "task_source": "O*NET", "ratings_source": "O*NET task_ratings.csv",
        "signal_mode": "Deterministic fallback", "rag_docs_used": 5, "overall_score": 28.17, "official_only_score": 28.17,
        "blended_score": 28.17, "score_composition": "official_only", "tasks_analyzed": 8,
        "task_coverage_summary": {"total_tasks": 8, "tasks_included": 8, "pct_included": 100.0, "incomplete_evidence": False},
        "rag_usage": {"rag_available": True, "rag_docs_retrieved": 5, "rag_used_for_classification": False},
        "timings_s": {"total_analysis_s": 36.4}}
MATCHED = {"status": "ambiguous", "needs_confirmation": True, "input_title": "Plumber",
           "onet_title": "Plumbers, Pipefitters, and Steamfitters", "onet_code": "47-2152.00", "match_score": 0.86,
           "candidates": [{"onet_code": "47-2152.00", "onet_title": "Plumbers, Pipefitters, and Steamfitters",
                           "matched_alias": "Plumber", "similarity_score": 0.86, "match_type": "Exact alternate title",
                           "explanation": "Exact alternate title"}]}
GENERIC = {"status": "generic", "needs_confirmation": False, "input_title": "asdfgh", "onet_title": None,
           "onet_code": None, "match_score": 0.0, "candidates": []}


OCCUPATIONS = pd.DataFrame({"O*NET-SOC Code": ["47-2152.00", "11-2021.00", "15-2051.00", "27-2032.00", "29-1141.00"],
                            "Title": ["Plumbers, Pipefitters, and Steamfitters", "Marketing Managers", "Data Scientists",
                                      "Choreographers", "Registered Nurses"]})
ALIASES = pd.DataFrame({"Job Title": ["Plumber", "Pipe Fitter", "Plumbing Contractor", "PLM", "Marketing Director",
                                      "Data Analyst", "Analytics Manager", "Nurse", "Staff Nurse", "Plumbers Helper"],
                        "O*NET-SOC Code": ["47-2152.00", "47-2152.00", "47-2152.00", "11-2021.00", "11-2021.00",
                                           "15-2051.00", "11-2021.00", "29-1141.00", "29-1141.00", "47-2152.00"]})


class FakePipeline:
    init_timings_s = {"data_loading_s": 1.2}
    datasets = SimpleNamespace(occupation_data=OCCUPATIONS, job_titles=ALIASES)

    def __init__(self, resolution=MATCHED, tasks=(TASK,), skills=(SKILL,)):
        self.resolution, self.tasks, self.skills = resolution, tasks, skills
        self.last_kwargs = None

    def suggest_occupations(self, job_role):
        return self.resolution

    def analyze(self, **kw):
        self.last_kwargs = kw
        return SimpleNamespace(report_html="<p/>", analysis_df=pd.DataFrame(list(self.tasks)),
                               skills_df=pd.DataFrame(list(self.skills)), careers_df=pd.DataFrame([CAREER]),
                               resources=[RESOURCE], overall_score=28.17, resolution=self.resolution, metadata=META)


def client(pipe=None):
    engine = EngineService(get_settings(), pipeline=pipe or FakePipeline())
    return TestClient(create_app(engine)), engine


def test_health_ready():
    c, _ = client()
    r = c.get("/v1/health").json()
    assert r["status"] == "ready" and r["engineReady"] is True and r["modelLoaded"] is False


def test_match_returns_candidates_camelcase():
    c, _ = client()
    r = c.post("/v1/match", json={"jobTitle": "Plumber"}).json()["resolution"]
    assert r["status"] == "ambiguous" and r["needsConfirmation"] is True
    assert r["candidates"][0]["onetCode"] == "47-2152.00"


def test_titles_endpoint():
    c, _ = client()
    r = c.get("/v1/titles", params={"q": "plum"}).json()
    assert r["suggestions"][0]["onetTitle"].startswith("Plumbers")
    assert "Marketing Managers" not in [x["onetTitle"] for x in r["suggestions"]]       # the old fuzzy "PLM" mistake


def test_analyze_maps_real_columns():
    pipe = FakePipeline(tasks=(TASK, TASK_BAD), skills=(SKILL, SKILL_HAVE))
    c, _ = client(pipe)
    r = c.post("/v1/analyze", json={"jobTitle": "Plumber", "skills": ["python"], "confirmedOnetCode": "47-2152.00"}).json()
    assert pipe.last_kwargs["current_skills"] == "python" and pipe.last_kwargs["confirmed_onet_code"] == "47-2152.00"
    assert r["overall"] == {"score": 28.17, "source": "engine", "band": "low"} and r["engineScore"] == 28.17
    t0, t1 = r["tasks"]
    assert t0["id"] == "23474" and t0["ratings"]["toolCoverage"] == 3.0 and t0["exposureScore"] == 50.0
    assert t1["exposureScore"] is None and t1["includedInAggregate"] is False          # NaN became null
    assert len(r["skillGap"]["have"]) == 1 and len(r["skillGap"]["notProvided"]) == 1
    assert r["skillGap"]["notProvided"][0]["bestUserMatch"] is None                      # "—" became null
    assert r["relatedCareers"][0]["onetCode"] == "49-9012.00"
    assert r["learningResources"][0]["verified"] is False
    assert r["evidence"]["taskCoverage"]["pctIncluded"] == 100.0                         # nested keys camelized
    codes = {w["code"] for w in r["warnings"]}
    assert {"MATCH_NOT_CONFIRMED", "HEURISTIC_SCORING", "INSUFFICIENT_EVIDENCE_TASKS"} <= codes
    assert "not a prediction" in r["disclaimer"]


def test_generic_match_is_flagged_and_has_no_band():
    c, _ = client(FakePipeline(resolution=GENERIC))
    r = c.post("/v1/analyze", json={"jobTitle": "asdfgh"}).json()
    assert r["overall"]["band"] is None
    assert "NO_ONET_MATCH" in {w["code"] for w in r["warnings"]}


def test_low_confidence_match_warning():
    res = {**MATCHED, "match_score": 0.465, "onet_title": "Choreographers"}
    c, _ = client(FakePipeline(resolution=res))
    r = c.post("/v1/analyze", json={"jobTitle": "Drone light show choreographer"}).json()
    assert "LOW_CONFIDENCE_MATCH" in {w["code"] for w in r["warnings"]}


@pytest.mark.parametrize("body", [{}, {"jobTitle": "a"}, {"jobTitle": "x" * 200},
                                  {"jobTitle": "Plumber", "confirmedOnetCode": "bad"},
                                  {"jobTitle": "Plumber", "skills": ["x" * 100]}])
def test_invalid_input_uses_error_format(body):
    c, _ = client()
    r = c.post("/v1/analyze", json=body)
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_INPUT"


def test_engine_not_ready_returns_503():
    engine = EngineService(get_settings())           # no pipeline, never started
    c = TestClient(create_app(engine))
    assert c.get("/v1/health").json()["status"] == "idle"
    r = c.post("/v1/match", json={"jobTitle": "Plumber"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "ENGINE_NOT_READY"


def test_internal_error_hides_details():
    class Boom(FakePipeline):
        def analyze(self, **kw):
            raise RuntimeError("secret path C:\\private\\file")
    c = TestClient(create_app(EngineService(get_settings(), pipeline=Boom())), raise_server_exceptions=False)
    r = c.post("/v1/analyze", json={"jobTitle": "Plumber"})
    assert r.status_code == 500 and r.json()["error"]["code"] == "INTERNAL" and "secret" not in r.text


def test_empty_skills_and_missing_keys_do_not_crash():
    raw = {"resolution": GENERIC, "metadata": {}, "analysis": [], "skills": [], "careers": [], "resources": []}
    r = build_analyze_response(raw)
    assert r.tasks == [] and r.skill_gap.user_skills_provided is False
