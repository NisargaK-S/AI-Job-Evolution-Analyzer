"""Regression tests for original title display, explicit confirmation, career recommendations, and skill mapping."""

from __future__ import annotations

from unittest.mock import patch

import numpy as np
import pandas as pd

import app
from ai_job_analyzer.careers import recommend_adjacent_careers
from ai_job_analyzer.config import get_settings
from ai_job_analyzer.data_loader import load_onet_datasets
from ai_job_analyzer.matcher import resolve_job_title
from ai_job_analyzer.pipeline import JobEvolutionPipeline
from ai_job_analyzer.report import create_report
from ai_job_analyzer.skills import analyze_skill_gaps
from ai_job_analyzer.task_analysis import extract_user_supplied_tasks


class _ConstantStubEmbedder:
    """Degenerate embedder returning identical vectors for all texts."""

    def encode(self, texts, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False):
        v = np.ones((len(texts), 384), dtype="float32")
        if normalize_embeddings:
            v = v / np.linalg.norm(v, axis=1, keepdims=True)
        return v


def test_report_displays_original_entered_title_and_onet_reference():
    analysis_df = pd.DataFrame(
        [
            {
                "Task": "Analyze business data and build dashboards.",
                "Exposure_Rank": 1,
                "Exposure_Score": 60.0,
                "Automation_Potential": 3.5,
                "Human_Dependency": 2.5,
                "Classification": "Moderate",
                "Task_Provenance": "O*NET Official Task",
                "Classification_Provenance": "Offline Heuristic Classification",
                "Evidence_Dimensions": "digital",
                "Signal_Status": "Fallback",
                "Ratings_Source": "O*NET task_ratings.csv",
                "Importance": 4.0,
                "rationale": "Digital analysis",
                "Included_In_Aggregate": True,
            }
        ]
    )
    html = create_report(
        role="Data Analyst",
        resolution={
            "status": "matched",
            "onet_title": "Business Intelligence Analysts",
            "onet_code": "15-2051.01",
        },
        task_source="O*NET",
        analysis_df=analysis_df,
        overall_score=61.66,
        skills_df=pd.DataFrame(),
        careers_df=pd.DataFrame(),
        resources=[],
        user_skills="",
        evidence_summary={
            "score_source": "ml_model",
            "task_based_score": 60.0,
            "ml_exposure": {
                "available": True,
                "score": 61.66,
                "model_name": "ridge",
                "scope": "US O*NET 31.0 occupation data",
            },
        },
    )
    assert "<h2>Data Analyst</h2>" in html
    assert "O*NET reference occupation:</b> Business Intelligence Analysts (15-2051.01)" in html
    assert "Model estimate based on the matched O*NET occupation." in html
    assert "Relevant related career matches could not be established" in html


def test_explicit_confirmation_required_for_ambiguous_roles():
    settings = get_settings()
    ds = load_onet_datasets(settings.data_dir)

    for role in ("Data Analyst", "Teacher"):
        res = resolve_job_title(role, ds)
        assert res["needs_confirmation"] is True
        assert len(res["candidates"]) >= 2

    pipe = JobEvolutionPipeline(settings=settings, datasets=ds, init_rag=False, load_embedder=False)
    with patch.object(app, "get_pipeline", return_value=pipe):
        radio_upd, msg, state = app.find_occupations("Data Analyst")
        assert radio_upd["value"] is None
        assert len(state["candidates"]) >= 2

        # Clicking Analyze without picking a choice must return confirmation_required
        _, _, _, meta_json, radio_upd2, _, _ = app.run_analysis(
            job_role="Data Analyst",
            job_description="",
            current_skills="",
            selected_candidate=None,
            candidate_state=state,
            history=[],
        )
        assert '"status": "confirmation_required"' in meta_json
        assert radio_upd2["value"] is None

        # Explicitly selecting the 2nd candidate passes that exact occupation into pipeline.analyze
        second_choice = radio_upd["choices"][1]
        expected_cand = state["candidates"][second_choice]
        with patch.object(pipe, "analyze", wraps=pipe.analyze) as spy_analyze:
            history, _, _, _, _, _, _ = app.run_analysis(
                job_role="Data Analyst",
                job_description="",
                current_skills="",
                selected_candidate=second_choice,
                candidate_state=state,
                history=[],
            )
            spy_analyze.assert_called_once()
            kwargs = spy_analyze.call_args.kwargs
            assert kwargs["confirmed_onet_code"] == expected_cand["onet_code"]
            assert kwargs["confirmed_onet_title"] == expected_cand["onet_title"]
            assert "<h2>Data Analyst</h2>" in history[-1]["content"]


def test_career_recommendations_differ_across_occupations_and_reject_degenerate(tmp_path):
    settings = get_settings()
    ds = load_onet_datasets(settings.data_dir)

    # 1. Degenerate constant embedder must NOT cache poisoned embeddings or return 0.000 Chief Executives
    deg_df = recommend_adjacent_careers(
        role="Registered Nurse",
        datasets=ds,
        onet_code="29-1141.00",
        embedder=_ConstantStubEmbedder(),
        cache_dir=tmp_path,
    )
    assert not (tmp_path / "career_embeddings.npz").exists()
    if not deg_df.empty:
        assert (deg_df["Similarity"] >= 0.05).all()

    # 2. Token-overlap fallback across distinct occupations produces distinct, non-zero recommendations
    rec_sets: list[tuple[str, ...]] = []
    for title, code in [
        ("Software Developers", "15-1252.00"),
        ("Registered Nurses", "29-1141.00"),
        ("Electricians", "47-2111.00"),
        ("Graphic Designers", "27-1024.00"),
    ]:
        df = recommend_adjacent_careers(
            role=title,
            datasets=ds,
            onet_code=code,
            embedder=None,
            cache_dir=tmp_path,
        )
        assert not df.empty, f"Expected non-empty recommendations for {title}"
        assert (df["Similarity"] >= 0.05).all()
        assert code not in df["Target_Code"].tolist()
        rec_sets.append(tuple(df["Target_Code"].tolist()))

    assert len(set(rec_sets)) == 4


def test_registered_nurse_software_skills_belong_strictly_to_soc():
    settings = get_settings()
    ds = load_onet_datasets(settings.data_dir)
    rn_code = "29-1141.00"
    official_rn_sw = set(
        ds.software_skills.loc[
            ds.software_skills["O*NET-SOC Code"].astype(str).str.strip() == rn_code,
            "Workplace Example",
        ]
        .astype(str)
        .str.strip()
        .tolist()
    )
    # Verify Henry Schein Dentrix is genuinely in O*NET software_skills.csv for 29-1141.00
    assert "Henry Schein Dentrix" in official_rn_sw

    skills_df, _ = analyze_skill_gaps(
        role="Registered Nurse",
        task_df=pd.DataFrame(),
        user_skills_text="",
        datasets=ds,
        onet_code=rn_code,
        embedder=None,
        llm_client=None,
    )
    sw_rows = skills_df[skills_df["Category"] == "Technical Skills & Software"]
    assert not sw_rows.empty
    for skill_name in sw_rows["Skill"].tolist():
        assert skill_name in official_rn_sw


def test_unrecognized_occupation_without_info_produces_no_score_or_fabricated_outputs():
    settings = get_settings()
    ds = load_onet_datasets(settings.data_dir)
    pipe = JobEvolutionPipeline(settings=settings, datasets=ds, init_rag=False, load_embedder=False)

    res = pipe.analyze(job_role="Quantum Unicorn Wizard", job_description="", current_skills="")
    assert res.overall_score is None
    assert res.metadata["status"] == "insufficient_input"
    assert res.metadata["score_source"] == "unavailable"
    assert res.analysis_df.empty
    assert res.skills_df.empty
    assert res.careers_df.empty
    assert res.resources == []
    assert "identify this occupation in O*NET" in res.report_html


def test_custom_occupation_with_substantive_info_uses_only_user_tasks():
    settings = get_settings()
    ds = load_onet_datasets(settings.data_dir)
    pipe = JobEvolutionPipeline(settings=settings, datasets=ds, init_rag=False, load_embedder=False)

    res = pipe.analyze(
        job_role="AI Workflow Architect",
        job_description=(
            "Design and test multi-step data pipelines using Python and SQL. "
            "Evaluate model outputs and document governance standards for stakeholders."
        ),
        force_custom=True,
    )
    assert res.overall_score is not None
    assert res.metadata["onet_code"] is None
    assert res.metadata["score_source"] == "task_based_fallback"
    assert res.metadata["ml_exposure"]["available"] is False
    assert (res.analysis_df["Task_Provenance"] == "User-Supplied Task").all()
    assert res.skills_df.empty
    assert res.careers_df.empty
    assert res.resources == []
    assert "<h2>AI Workflow Architect</h2>" in res.report_html
    assert "User-supplied tasks (deterministic task-based estimate; equal-weight)" in res.report_html
    assert "Supplementary/template estimate" not in res.report_html


def test_extract_user_supplied_tasks_ignores_intro_and_unwraps_lines():
    # 1 & 2. Multiline introductory description followed by numbered tasks
    text_with_intro = (
        "An AI Workflow Architect designs and implements AI-powered\n"
        "workflows for business operations.\n"
        "1. Design multi-step LLM agent pipelines for document routing.\n"
        "2. Evaluate prompt reliability and output schemas using test suites.\n"
    )
    df1 = extract_user_supplied_tasks(text_with_intro)
    assert df1["Task"].tolist() == [
        "Design multi-step LLM agent pipelines for document routing.",
        "Evaluate prompt reliability and output schemas using test suites.",
    ]
    assert (df1["Task_Provenance"] == "User-Supplied Task").all()

    # 2b. Multiline introductory sentence alone does not split into fragment tasks
    intro_only = (
        "An AI Workflow Architect designs and implements AI-powered\n"
        "workflows for business operations."
    )
    df_intro = extract_user_supplied_tasks(intro_only)
    assert df_intro.empty

    # 3. Valid unnumbered task statements (including wrapped lines) are extracted
    unnumbered = (
        "Analyze customer churn data using Python and SQL.\n"
        "Build weekly executive dashboards\n"
        "and statistical forecasts for leadership."
    )
    df_un = extract_user_supplied_tasks(unnumbered)
    assert df_un["Task"].tolist() == [
        "Analyze customer churn data using Python and SQL.",
        "Build weekly executive dashboards and statistical forecasts for leadership.",
    ]
    assert (df_un["Task_Provenance"] == "User-Supplied Task").all()


def test_ai_workflow_architect_six_numbered_tasks_accepted():
    settings = get_settings()
    ds = load_onet_datasets(settings.data_dir)
    pipe = JobEvolutionPipeline(settings=settings, datasets=ds, init_rag=False, load_embedder=False)

    description = (
        "An AI Workflow Architect designs and implements AI-powered\n"
        "workflows for business operations.\n\n"
        "Day-to-day tasks:\n"
        "1. Design multi-step LLM and automation pipelines across internal tools.\n"
        "2. Evaluate prompt reliability, latency, and output quality against\n"
        "business requirements.\n"
        "3. Integrate Python APIs and vector databases into production workflows.\n"
        "4. Monitor system performance and troubleshoot failed pipeline runs.\n"
        "5. Document workflow architecture, guardrails, and escalation procedures.\n"
        "6. Coordinate with operations stakeholders to prioritize automation targets."
    )

    res = pipe.analyze(
        job_role="AI Workflow Architect",
        job_description=description,
        force_custom=True,
    )
    assert res.overall_score is not None
    assert res.metadata["score_source"] == "task_based_fallback"
    assert res.metadata["ml_exposure"]["available"] is False
    assert len(res.analysis_df) == 6
    assert (res.analysis_df["Task_Provenance"] == "User-Supplied Task").all()
    assert not any("AI-powered" in t for t in res.analysis_df["Task"].tolist())
    assert any(
        "Evaluate prompt reliability, latency, and output quality against business requirements." == t
        for t in res.analysis_df["Task"].tolist()
    )
    assert res.skills_df.empty
    assert res.careers_df.empty
    assert res.resources == []
