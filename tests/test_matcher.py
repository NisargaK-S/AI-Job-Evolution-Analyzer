"""Unit tests for top-3 O*NET occupation matching."""

import pandas as pd

from ai_job_analyzer.data_loader import ONETDatasets, normalize_text
from ai_job_analyzer.matcher import rank_occupation_candidates, resolve_job_title


def _sample_datasets() -> ONETDatasets:
    occ = pd.DataFrame(
        [
            {"O*NET-SOC Code": "47-2152.00", "Title": "Plumbers, Pipefitters, and Steamfitters", "Description": "Install pipes"},
            {"O*NET-SOC Code": "15-2051.00", "Title": "Data Scientists", "Description": "Analyze data"},
            {"O*NET-SOC Code": "15-2051.01", "Title": "Business Intelligence Analysts", "Description": "BI dashboards"},
            {"O*NET-SOC Code": "25-2031.00", "Title": "Secondary School Teachers", "Description": "Teach students"},
        ]
    )
    jt = pd.DataFrame(
        [
            {"O*NET-SOC Code": "47-2152.00", "Title": "Plumbers, Pipefitters, and Steamfitters", "Job Title": "Plumber", "Short Title": "Plumber"},
            {"O*NET-SOC Code": "15-2051.01", "Title": "Business Intelligence Analysts", "Job Title": "Business Intelligence Analyst", "Short Title": "BI Analyst"},
            {"O*NET-SOC Code": "15-2051.00", "Title": "Data Scientists", "Job Title": "Data Analyst", "Short Title": "Data Analyst"},
            {"O*NET-SOC Code": "25-2031.00", "Title": "Secondary School Teachers", "Job Title": "High School Teacher", "Short Title": "Teacher"},
        ]
    )
    for col in ["Job Title", "Title", "Short Title"]:
        jt[f"__normalized_{col.lower().replace(' ', '_')}"] = jt[col].map(normalize_text)

    return ONETDatasets(
        occupation_data=occ,
        job_titles=jt,
        task_statements=pd.DataFrame(),
        task_ratings=pd.DataFrame(),
        software_skills=pd.DataFrame(),
    )


def test_exact_match():
    ds = _sample_datasets()
    res = resolve_job_title("Plumber", ds)
    assert res["status"] == "matched"
    assert res["onet_code"] == "47-2152.00"
    assert len(res["candidates"]) >= 1


def test_spelling_variation_and_partial_match():
    ds = _sample_datasets()
    cands = rank_occupation_candidates("Plumberr", ds, top_n=3)
    assert len(cands) >= 1
    assert cands[0].onet_code == "47-2152.00"


def test_ambiguous_returns_unique_top_candidates():
    ds = _sample_datasets()
    cands = rank_occupation_candidates("Analyst", ds, top_n=3)
    codes = [c.onet_code for c in cands]
    assert len(codes) == len(set(codes))


def test_invalid_input():
    ds = _sample_datasets()
    assert resolve_job_title("   ", ds)["status"] == "invalid"
    assert resolve_job_title("!!!", ds)["status"] == "invalid"
    assert resolve_job_title("xyzzqwerty12345", ds)["status"] == "generic"


def test_data_analyst_and_data_scientist_regression():
    occ = pd.DataFrame(
        [
            {"O*NET-SOC Code": "19-1029.01", "Title": "Bioinformatics Scientists", "Description": "Genomics"},
            {"O*NET-SOC Code": "15-2051.01", "Title": "Business Intelligence Analysts", "Description": "BI and data"},
            {"O*NET-SOC Code": "15-2051.00", "Title": "Data Scientists", "Description": "Analyze data"},
        ]
    )
    jt = pd.DataFrame(
        [
            {"O*NET-SOC Code": "19-1029.01", "Title": "Bioinformatics Scientists", "Job Title": "Data Analyst", "Short Title": "", "Source(s)": "10"},
            {"O*NET-SOC Code": "15-2051.01", "Title": "Business Intelligence Analysts", "Job Title": "Data Analyst", "Short Title": "", "Source(s)": "02,08,10"},
            {"O*NET-SOC Code": "15-2051.00", "Title": "Data Scientists", "Job Title": "Data Analyst", "Short Title": "", "Source(s)": "08"},
        ]
    )
    for col in ["Job Title", "Title", "Short Title"]:
        jt[f"__normalized_{col.lower().replace(' ', '_')}"] = jt[col].map(normalize_text)

    ds = ONETDatasets(
        occupation_data=occ,
        job_titles=jt,
        task_statements=pd.DataFrame(),
        task_ratings=pd.DataFrame(),
        software_skills=pd.DataFrame(),
    )

    da = resolve_job_title("Data Analyst", ds)
    assert da["onet_code"] != "19-1029.01"
    assert da["onet_code"] in {"15-2051.01", "15-2051.00"}
    assert da["needs_confirmation"] is True

    dsci = resolve_job_title("Data Scientist", ds)
    assert dsci["onet_code"] == "15-2051.00"
    assert dsci["needs_confirmation"] is False
