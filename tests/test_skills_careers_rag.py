"""Unit tests for skills gap analysis, career recommendations, and RAG."""

from pathlib import Path
import pandas as pd

from ai_job_analyzer.careers import recommend_adjacent_careers
from ai_job_analyzer.data_loader import ONETDatasets
from ai_job_analyzer.rag import ONETRagStore
from ai_job_analyzer.skills import analyze_skill_gaps


def _datasets() -> ONETDatasets:
    occ = pd.DataFrame(
        [
            {"O*NET-SOC Code": "15-2051.00", "Title": "Data Scientists", "Description": "Analyze complex data with Python and SQL."},
            {"O*NET-SOC Code": "15-2051.01", "Title": "Business Intelligence Analysts", "Description": "Build SQL dashboards and analyze business data."},
            {"O*NET-SOC Code": "47-2152.00", "Title": "Plumbers, Pipefitters, and Steamfitters", "Description": "Install and repair residential water pipes."},
        ]
    )
    sw = pd.DataFrame(
        [
            {"O*NET-SOC Code": "15-2051.00", "Title": "Data Scientists", "Workplace Example": "Python", "Element ID": "1", "Element Name": "OO", "Hot Technology": "Y", "In Demand": "Y"},
            {"O*NET-SOC Code": "15-2051.00", "Title": "Data Scientists", "Workplace Example": "SQL", "Element ID": "2", "Element Name": "DB", "Hot Technology": "Y", "In Demand": "N"},
            {"O*NET-SOC Code": "15-2051.01", "Title": "Business Intelligence Analysts", "Workplace Example": "SQL", "Element ID": "2", "Element Name": "DB", "Hot Technology": "Y", "In Demand": "Y"},
        ]
    )
    tasks = pd.DataFrame(
        [
            {"O*NET-SOC Code": "15-2051.00", "Title": "Data Scientists", "Task ID": 1, "Task": "Analyze datasets"},
            {"O*NET-SOC Code": "47-2152.00", "Title": "Plumbers, Pipefitters, and Steamfitters", "Task ID": 1, "Task": "Repair pipes"},
        ]
    )
    return ONETDatasets(
        occupation_data=occ,
        job_titles=pd.DataFrame(),
        task_statements=tasks,
        task_ratings=pd.DataFrame(),
        software_skills=sw,
    )


def test_skill_gap_empty_and_matched_skills():
    ds = _datasets()
    tasks_df = pd.DataFrame([{"Task ID": 1, "Task": "Analyze data"}])

    df_empty, notes = analyze_skill_gaps("Data Scientists", tasks_df, "", ds, onet_code="15-2051.00")
    assert not df_empty.empty
    assert (df_empty["Status"] == "Not provided").all()
    assert "Priority" in df_empty.columns
    assert set(df_empty["Priority"]).issubset({"Core", "Important", "Optional", "Unclassified"})
    assert notes  # explicitly notes missing official Skills/Knowledge CSVs

    df_have, _ = analyze_skill_gaps("Data Scientists", tasks_df, "Python, SQL", ds, onet_code="15-2051.00")
    py_row = df_have[df_have["Skill"] == "Python"].iloc[0]
    assert py_row["Status"] == "Have"


def test_career_recommendations_excludes_source_and_duplicates():
    ds = _datasets()
    careers = recommend_adjacent_careers("Data Scientists", ds, onet_code="15-2051.00", top_k=5)
    assert not careers.empty
    assert "15-2051.00" not in careers["Target_Code"].tolist()
    assert len(careers["Target_Code"].unique()) == len(careers)


def test_rag_occupation_filtering_and_fallback(tmp_path: Path):
    ds = _datasets()
    store = ONETRagStore(index_dir=tmp_path / "rag", embedder=None)
    store.ensure_ready(ds, rebuild=False)

    docs = store.retrieve("pipes", onet_code="47-2152.00", top_k=5)
    assert docs
    assert all(d["onet_code"] == "47-2152.00" for d in docs)

    # Never leaks another occupation when querying a non-existent code
    assert store.retrieve("pipes", onet_code="99-9999.00", top_k=5) == []


def test_skill_matching_rejects_false_product_equivalences():
    from pathlib import Path
    from ai_job_analyzer.data_loader import load_onet_datasets
    from ai_job_analyzer.resources import get_learning_resources
    from ai_job_analyzer.skills import _score_skill_pair, _expand_skill_variants

    repo_root = Path(__file__).resolve().parents[1]
    ds = load_onet_datasets(repo_root / "data")
    tasks_8 = ds.task_statements[ds.task_statements["O*NET-SOC Code"] == "13-2051.00"].head(8)

    df, notes = analyze_skill_gaps(
        role="Financial Analyst",
        task_df=tasks_8,
        user_skills_text="Excel, SQL, Power BI, Python, Financial Modeling, Data Visualization, Statistics",
        datasets=ds,
        onet_code="13-2051.00",
        embedder=None,
        llm_client=None,
    )

    by_skill = df.set_index("Skill")
    # Legitimate exact/alias matches
    assert by_skill.loc["Microsoft Excel", "Status"] == "Have"
    assert by_skill.loc["Structured query language SQL", "Status"] == "Have"
    assert by_skill.loc["Microsoft Power BI", "Status"] == "Have"
    assert by_skill.loc["Financial modeling software", "Status"] == "Have"
    assert by_skill.loc["Data visualization software", "Status"] == "Have"

    # Product-specific tools must NOT be marked Have from generic inputs
    for non_equiv in [
        "DealMaven Modeling ToolPack for Excel",
        "Pi Blue OptWorks Excel",
        "Microsoft SQL Server",
        "Microsoft SQL Server Reporting Services SSRS",
        "Oracle Business Intelligence Enterprise Edition",
    ]:
        if non_equiv in by_skill.index:
            assert by_skill.loc[non_equiv, "Status"] != "Have"
            assert by_skill.loc[non_equiv, "Similarity"] < 0.75

    # Missing Skills/Knowledge for 13-2051.00 must be disclosed and use Inferred Competency, not fabricated official ratings
    assert not df["Category"].isin(["Core & Transferable Competencies", "Knowledge Areas"]).any()
    assert (df["Category"] == "Inferred Competency").any()
    assert any("lacks complete Skills (30.1) or Knowledge (31.0)" in n for n in notes)

    # Embedding similarity alone must not mark a vendor-specific Technology Stack item as Have
    score, basis = _score_skill_pair(
        _expand_skill_variants("Oracle Business Intelligence Enterprise Edition"),
        _expand_skill_variants("Power BI"),
        emb_sim=0.92,
        is_tech_stack=True,
        have_threshold=0.75,
    )
    assert score < 0.75
    assert basis == "Semantic embedding similarity"

    # Learning resources must prioritize Missing Important skills (e.g. Tableau) and exclude Have skills
    res = get_learning_resources("Financial Analyst", df, settings=None, max_skills=4)
    res_skills = list(dict.fromkeys(r["skill"] for r in res))
    assert "Tableau" in res_skills
    have_skills = set(df[df["Status"] == "Have"]["Skill"])
    assert not (set(res_skills) & have_skills)


def test_plumber_corroboration_uses_full_onet_tasks():
    from pathlib import Path
    from ai_job_analyzer.data_loader import load_onet_datasets
    from ai_job_analyzer.task_analysis import build_role_tasks

    repo_root = Path(__file__).resolve().parents[1]
    ds = load_onet_datasets(repo_root / "data")
    tasks_8, _ = build_role_tasks("Plumber", "47-2152.00", ds, "", None, max_tasks=8)
    assert len(tasks_8) == 8

    df, _ = analyze_skill_gaps(
        role="Plumber",
        task_df=tasks_8,
        user_skills_text="",
        datasets=ds,
        onet_code="47-2152.00",
        embedder=None,
        llm_client=None,
    )
    # Official Core Competencies & Knowledge preserved
    assert df["Category"].isin(["Core & Transferable Competencies", "Knowledge Areas"]).any()
    # Full 30-task corroboration elevates CAD/drafting tools above Bookkeeping/ASP
    tech_skills = df[df["Category"] == "Technical Skills & Software"]["Skill"].tolist()
    assert any("CAD" in s or "Autodesk" in s or "drafting" in s.lower() for s in tech_skills[:3])


def test_skill_categories_separated_and_technical_resources_prioritized():
    from pathlib import Path
    from ai_job_analyzer.data_loader import load_onet_datasets
    from ai_job_analyzer.resources import get_learning_resources
    from ai_job_analyzer.task_analysis import build_role_tasks

    repo_root = Path(__file__).resolve().parents[1]
    ds = load_onet_datasets(repo_root / "data")
    tasks_bi, _ = build_role_tasks("Business Intelligence Analysts", "15-2051.01", ds, "", None, max_tasks=8)

    # 1. No skills supplied -> Not provided, suggested_profile mode
    df_empty, _ = analyze_skill_gaps(
        role="Business Intelligence Analysts",
        task_df=tasks_bi,
        user_skills_text="",
        datasets=ds,
        onet_code="15-2051.01",
    )
    assert (df_empty["Status"] == "Not provided").all()
    assert {"Technical Skills & Software", "Knowledge Areas", "Core & Transferable Competencies"}.issubset(
        set(df_empty["Category"])
    )
    res_empty = get_learning_resources("Business Intelligence Analysts", df_empty, settings=None, max_skills=4)
    assert res_empty and res_empty[0]["mode"] == "suggested_profile"
    assert all(r["verified"] == "false" for r in res_empty)
    # Technical/knowledge skills must not be displaced by Reading Comprehension / Active Listening
    res_empty_skills = {r["skill"] for r in res_empty}
    assert not (res_empty_skills & {"Reading Comprehension", "Active Listening", "Speaking"})

    # 2. Skills supplied -> technical gaps prioritized, Have excluded
    df_with_skills, _ = analyze_skill_gaps(
        role="Business Intelligence Analysts",
        task_df=tasks_bi,
        user_skills_text="Excel, SQL, Power BI",
        datasets=ds,
        onet_code="15-2051.01",
    )
    res_gaps = get_learning_resources("Business Intelligence Analysts", df_with_skills, settings=None, max_skills=4)
    assert res_gaps and res_gaps[0]["mode"] == "personalized_gaps"
    have_skills = set(df_with_skills[df_with_skills["Status"] == "Have"]["Skill"])
    assert not ({r["skill"] for r in res_gaps} & have_skills)


def test_plumber_learning_resources_deprioritize_unclassified_software():
    from pathlib import Path
    from ai_job_analyzer.data_loader import load_onet_datasets
    from ai_job_analyzer.resources import get_learning_resources
    from ai_job_analyzer.task_analysis import build_role_tasks
    from ai_job_analyzer.report import create_report

    repo_root = Path(__file__).resolve().parents[1]
    ds = load_onet_datasets(repo_root / "data")
    tasks_8, _ = build_role_tasks("Plumber", "47-2152.00", ds, "", None, max_tasks=8)
    df, _ = analyze_skill_gaps(
        role="Plumber",
        task_df=tasks_8,
        user_skills_text="",
        datasets=ds,
        onet_code="47-2152.00",
    )
    res = get_learning_resources("Plumbers, Pipefitters, and Steamfitters", df, settings=None, max_skills=4)
    res_skills = list(dict.fromkeys(r["skill"] for r in res))
    # Supported Core/Important Knowledge & Competencies must lead instead of 4 Unclassified CAD tools
    assert any(s in res_skills for s in ["Building and Construction", "Mechanical", "Design", "Critical Thinking"])
    assert not all("CAD" in s or "Autodesk" in s or "drafting" in s.lower() for s in res_skills)
    # Original Unclassified priorities in skills_df must never be overwritten
    assert (df[df["Skill"] == "AEC Design Group CADPIPE"]["Priority"] == "Unclassified").all()

    # Empty eligible recommendation list produces a clear message in report
    all_have = df.copy()
    all_have["Status"] = "Have"
    assert get_learning_resources("Plumber", all_have, settings=None, max_skills=4) == []
    html_out = create_report(
        role="Plumber",
        resolution={"status": "matched", "onet_code": "47-2152.00", "onet_title": "Plumbers, Pipefitters, and Steamfitters"},
        task_source="O*NET",
        analysis_df=pd.DataFrame([{"Task ID": 1, "Task": "Repair pipes", "Exposure_Score": 25.0, "Automation_Potential": 2.0, "Human_Dependency": 4.0, "Classification": "Human-dependent", "Exposure_Rank": 1}]),
        overall_score=25.0,
        skills_df=all_have,
        careers_df=pd.DataFrame(columns=["Source_Code", "Target_Code", "Career", "Similarity", "Reason"]),
        resources=[],
        user_skills="all",
    )
    assert "additional learning resources are not required" in html_out
