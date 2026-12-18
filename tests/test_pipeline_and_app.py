"""Integration tests for end-to-end pipeline and Gradio app startup."""

import os
from pathlib import Path

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import app as gradio_app
from ai_job_analyzer.config import Settings
from ai_job_analyzer.data_loader import load_onet_datasets
from ai_job_analyzer.pipeline import JobEvolutionPipeline


def test_gradio_demo_builds():
    demo = gradio_app.build_demo()
    assert demo is not None


def test_pipeline_runs_end_to_end_without_llm_key(tmp_path: Path):
    repo_root = Path(__file__).resolve().parents[1]
    settings = Settings(
        repo_root=repo_root,
        data_dir=repo_root / "data",
        cache_dir=tmp_path / ".cache",
        rag_index_dir=tmp_path / ".cache" / "rag",
        groq_api_key="",  # Force offline deterministic fallback
    )
    datasets = load_onet_datasets(settings.data_dir)
    pipeline = JobEvolutionPipeline(
        settings=settings,
        datasets=datasets,
        init_rag=True,
        load_embedder=False,  # Skip heavy model load in unit test; test fallback path
    )
    result = pipeline.analyze(
        job_role="Plumber",
        current_skills="pipe repair, blueprint reading",
    )
    assert result.resolution["onet_code"] == "47-2152.00"
    assert 0.0 <= result.overall_score <= 100.0
    assert result.metadata["task_source"] == "O*NET"
    assert result.metadata["signal_mode"] == "Deterministic fallback"
    assert "Plumbers, Pipefitters, and Steamfitters" in result.report_html


def test_app_rejects_stale_candidate_selection_on_role_change(tmp_path: Path, monkeypatch):
    import json
    repo_root = Path(__file__).resolve().parents[1]
    settings = Settings(
        repo_root=repo_root,
        data_dir=repo_root / "data",
        cache_dir=tmp_path / ".cache",
        rag_index_dir=tmp_path / ".cache" / "rag",
        groq_api_key="",
    )
    datasets = load_onet_datasets(settings.data_dir)
    pipeline = JobEvolutionPipeline(
        settings=settings,
        datasets=datasets,
        init_rag=False,
        load_embedder=False,
    )
    monkeypatch.setattr(gradio_app, "get_pipeline", lambda: pipeline)

    # 1. Search Data Analyst, then change to Plumber and analyze -> must reject stale state
    radio_da, _, state_da = gradio_app.find_occupations("Data Analyst")
    selected_da = radio_da["choices"][0]
    hist1, _, _, meta1, _, _, new_state1 = gradio_app.run_analysis(
        "Plumber", "", "", selected_da, state_da, []
    )
    assert hist1 == []
    assert json.loads(meta1)["status"] == "stale_selection_rejected"
    assert new_state1 == {}

    # 2. Search Civil Engineer, then change to Software Developer and analyze -> must reject stale state
    radio_ce, _, state_ce = gradio_app.find_occupations("Civil Engineer")
    selected_ce = radio_ce["choices"][0]
    hist2, _, _, meta2, _, _, new_state2 = gradio_app.run_analysis(
        "Software Developer", "", "", selected_ce, state_ce, []
    )
    assert hist2 == []
    assert json.loads(meta2)["status"] == "stale_selection_rejected"
    assert new_state2 == {}

    # 3. Search and analyze without changing the role -> succeeds with Civil Engineers
    hist3, _, _, meta3, _, _, _ = gradio_app.run_analysis(
        "Civil Engineer", "", "", selected_ce, state_ce, []
    )
    assert len(hist3) == 2
    assert json.loads(meta3)["onet_code"] == "17-2051.00"

    # 4. Change role and search again -> updates state and analyzes Software Developers
    radio_sd, _, state_sd = gradio_app.find_occupations("Software Developer")
    selected_sd = radio_sd["choices"][0]
    hist4, _, _, meta4, _, _, _ = gradio_app.run_analysis(
        "Software Developer", "", "", selected_sd, state_sd, []
    )
    assert len(hist4) == 2
    assert json.loads(meta4)["onet_code"] == "15-1252.00"


def test_direct_analyze_ambiguous_role_confirms_then_runs(tmp_path: Path, monkeypatch):
    import json
    repo_root = Path(__file__).resolve().parents[1]
    settings = Settings(
        repo_root=repo_root,
        data_dir=repo_root / "data",
        cache_dir=tmp_path / ".cache",
        rag_index_dir=tmp_path / ".cache" / "rag",
        groq_api_key="",
    )
    datasets = load_onet_datasets(settings.data_dir)
    pipeline = JobEvolutionPipeline(
        settings=settings,
        datasets=datasets,
        init_rag=False,
        load_embedder=False,
    )
    monkeypatch.setattr(gradio_app, "get_pipeline", lambda: pipeline)

    # 1. Click Analyze Job directly on ambiguous role without clicking Find first
    hist1, _, _, meta1, radio1, _, state1 = gradio_app.run_analysis(
        "Financial Analyst", "", "", None, {}, []
    )
    assert hist1 == []
    assert json.loads(meta1)["status"] == "confirmation_required"
    assert state1["source_role"] == "financial analyst"
    assert state1["raw_role"] == "Financial Analyst"
    assert isinstance(state1["candidates"], dict) and len(state1["candidates"]) >= 2

    # 2. Select candidate and click Analyze Job again -> must run analysis, not loop
    assert radio1["value"] is None
    selected = radio1["choices"][0]
    hist2, task_df2, _, meta2, _, _, _ = gradio_app.run_analysis(
        "Financial Analyst", "", "", selected, state1, hist1
    )
    assert len(hist2) == 2
    assert not task_df2.empty
    parsed_meta2 = json.loads(meta2)
    assert parsed_meta2["onet_code"] == state1["candidates"][selected]["onet_code"]
    assert "AI Job Evolution Analyzer" in hist2[-1]["content"]


def test_custom_occupation_and_insufficient_evidence_paths(tmp_path: Path):
    import pandas as pd
    from ai_job_analyzer.scoring import calculate_exposure_scores
    from ai_job_analyzer.report import create_report

    repo_root = Path(__file__).resolve().parents[1]
    settings = Settings(
        repo_root=repo_root,
        data_dir=repo_root / "data",
        cache_dir=tmp_path / ".cache",
        rag_index_dir=tmp_path / ".cache" / "rag",
        groq_api_key="",
    )
    datasets = load_onet_datasets(settings.data_dir)
    pipeline = JobEvolutionPipeline(
        settings=settings,
        datasets=datasets,
        init_rag=False,
        load_embedder=False,
    )

    # Custom occupation path must not force an O*NET code
    res_custom = pipeline.analyze(
        job_role="AI Automation Engineer",
        job_description="Design LLM workflows and integrate APIs.",
        current_skills="Python, APIs",
        force_custom=True,
    )
    assert res_custom.resolution["status"] == "generic"
    assert res_custom.metadata["onet_code"] is None
    assert "AI Automation Engineer" in res_custom.report_html

    # Insufficient evidence path returns overall_score=None and Unavailable in report
    tasks_df = pd.DataFrame([{"Task ID": 1, "Task": "Test task", "Importance": 3.0}])
    bad_signals = pd.DataFrame(
        [{"Task ID": 1, "tool_coverage": None, "trend_momentum": None, "judgment_reliance": None}]
    )
    scored_df, overall = calculate_exposure_scores(tasks_df, bad_signals)
    assert overall is None
    html_out = create_report(
        role="Test Role",
        resolution={"status": "generic", "onet_code": None, "onet_title": None},
        task_source="Deterministic fallback",
        analysis_df=scored_df,
        overall_score=overall,
        skills_df=pd.DataFrame(columns=["Skill", "Category", "Priority", "Source", "Best_User_Match", "Similarity", "Status", "Reason"]),
        careers_df=pd.DataFrame(columns=["Source_Code", "Target_Code", "Career", "Similarity", "Reason"]),
        resources=[],
        user_skills="",
    )
    assert "Unavailable (Insufficient evidence)" in html_out


def test_data_analyst_confirmation_explanations_and_skill_rerun(tmp_path: Path, monkeypatch):
    import json
    repo_root = Path(__file__).resolve().parents[1]
    settings = Settings(
        repo_root=repo_root,
        data_dir=repo_root / "data",
        cache_dir=tmp_path / ".cache",
        rag_index_dir=tmp_path / ".cache" / "rag",
        groq_api_key="",
    )
    datasets = load_onet_datasets(settings.data_dir)
    pipeline = JobEvolutionPipeline(
        settings=settings,
        datasets=datasets,
        init_rag=False,
        load_embedder=False,
    )
    monkeypatch.setattr(gradio_app, "get_pipeline", lambda: pipeline)

    # 1. Broad title "Data Analyst" requires confirmation and provides grounded explanations
    res = pipeline.suggest_occupations("Data Analyst")
    assert res["needs_confirmation"] is True
    assert len(res["candidates"]) >= 2
    for c in res["candidates"]:
        assert c.get("description")
        assert c.get("distinction")

    radio, status_md, state = gradio_app.find_occupations("Data Analyst")
    assert "Distinguishing focus" in status_md
    bi_choice = next(ch for ch in radio["choices"] if "15-2051.01" in ch)

    # 2. Confirm Business Intelligence Analysts with no skills -> Not provided + Suggested Learning Areas
    hist1, _, _, meta1, _, _, _ = gradio_app.run_analysis(
        "Data Analyst", "", "", bi_choice, state, []
    )
    assert json.loads(meta1)["onet_code"] == "15-2051.01"
    report1 = hist1[-1]["content"]
    assert "Suggested Learning Areas (No Current Skills Supplied)" in report1
    assert "Offline heuristic" in report1
    assert "similarity-based suggestions" in report1.lower()

    # 3. Edit skills and rerun on same confirmed occupation -> Have/Missing + personalized resources
    hist2, _, skills_df2, meta2, _, _, _ = gradio_app.run_analysis(
        "Data Analyst", "", "Excel, SQL, Python, Power BI, Statistics, Data Visualization", bi_choice, state, hist1
    )
    assert json.loads(meta2)["onet_code"] == "15-2051.01"
    assert (skills_df2["Status"] == "Have").any()
    assert "Skill-Gap Learning Resources" in hist2[-1]["content"]


def test_provenance_coverage_summary_and_mocked_llm_mode(tmp_path: Path):
    import json
    from types import SimpleNamespace
    from ai_job_analyzer.llm_client import LLMClient

    repo_root = Path(__file__).resolve().parents[1]
    settings = Settings(
        repo_root=repo_root,
        data_dir=repo_root / "data",
        cache_dir=tmp_path / ".cache",
        rag_index_dir=tmp_path / ".cache" / "rag",
        groq_api_key="",
        llm_cache_enabled=False,
    )
    datasets = load_onet_datasets(settings.data_dir)

    # 1. Offline mode: O*NET Official Task + Offline Heuristic Classification + full coverage
    pipe_off = JobEvolutionPipeline(settings=settings, datasets=datasets, init_rag=False, load_embedder=False)
    res_off = pipe_off.analyze(
        job_role="Business Intelligence Analysts",
        confirmed_onet_code="15-2051.01",
        confirmed_onet_title="Business Intelligence Analysts",
    )
    cov = res_off.metadata["task_coverage_summary"]
    assert cov["total_tasks"] == 8
    assert cov["tasks_included"] == 8
    assert cov["tasks_excluded"] == 0
    assert "O*NET Official Task" in res_off.report_html
    assert "Offline Heuristic Classification" in res_off.report_html

    # Insufficient custom input without description/tasks produces no score or template tasks
    res_inc = pipe_off.analyze(
        job_role="Custom Role",
        job_description="",
        force_custom=True,
    )
    assert res_inc.overall_score is None
    assert res_inc.metadata["status"] == "insufficient_input"
    assert res_inc.metadata["task_coverage_summary"]["total_tasks"] == 0
    assert "Evidence &amp; Score Integrity:" in res_off.report_html

    # 2. Mocked LLM mode: custom role gets AI-Generated Supplementary Task + LLM-Assisted Classification
    class _FakeCompletions:
        def create(self, **kwargs):
            prompt_text = kwargs["messages"][1]["content"]
            if "Generate up to" in prompt_text:
                payload = {
                    "tasks": [
                        {"task_id": 1, "task": "Design automated LLM agent workflows and tool integrations."},
                        {"task_id": 2, "task": "Evaluate prompt reliability and output schemas."},
                        {"task_id": 3, "task": "Monitor API latency and error budgets."},
                        {"task_id": 4, "task": "Document system architecture and safety guardrails."},
                    ]
                }
            elif "task_signals" in prompt_text:
                payload = {
                    "task_signals": [
                        {"task_id": 1, "evidence_dimensions": ["digital", "judgment"], "tool_coverage": 4, "trend_momentum": 4, "judgment_reliance": 3, "rationale": "Uses LLM tooling with design judgment."},
                        {"task_id": 2, "evidence_dimensions": ["measurement", "judgment"], "tool_coverage": 3, "trend_momentum": 4, "judgment_reliance": 4, "rationale": "Requires human evaluation criteria."},
                        {"task_id": 3, "evidence_dimensions": ["digital", "measurement"], "tool_coverage": 4, "trend_momentum": 4, "judgment_reliance": 2, "rationale": "Automated telemetry monitoring."},
                        {"task_id": 4, "evidence_dimensions": ["administration"], "tool_coverage": 4, "trend_momentum": 3, "judgment_reliance": 3, "rationale": "Documentation with architectural context."},
                    ]
                }
            else:
                payload = {"skills": [{"skill": "Workflow orchestration", "status": "Missing", "reason": "Core skill"}]}
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
            )

    fake_groq = SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions()))
    llm = LLMClient(settings=settings, client=fake_groq)
    pipe_llm = JobEvolutionPipeline(
        settings=settings, datasets=datasets, llm_client=llm, init_rag=False, load_embedder=False
    )
    res_llm = pipe_llm.analyze(
        job_role="AI Automation Engineer",
        job_description=(
            "Design automated LLM agent workflows and tool integrations. "
            "Evaluate prompt reliability and output schemas. "
            "Monitor API latency and error budgets. "
            "Document system architecture and safety guardrails."
        ),
        force_custom=True,
    )
    assert res_llm.metadata["signal_mode"] == "LLM"
    assert res_llm.metadata["task_coverage_summary"]["total_tasks"] == 4
    assert "User-Supplied Task" in res_llm.report_html
    assert "LLM-Assisted Classification" in res_llm.report_html


def test_evidence_coverage_dimensions_rag_and_empty_datasets(tmp_path: Path):
    import pandas as pd
    from types import SimpleNamespace
    import json
    from ai_job_analyzer.data_loader import ONETDatasets
    from ai_job_analyzer.llm_client import LLMClient
    from ai_job_analyzer.rag import ONETRagStore
    from ai_job_analyzer.scoring import compute_score_breakdown

    def _make_ds(tasks_rows, rating_rows, sw_rows=None):
        return ONETDatasets(
            occupation_data=pd.DataFrame([{"O*NET-SOC Code": "99-1000.00", "Title": "Test Analyst", "Description": "Analyze systems."}]),
            job_titles=pd.DataFrame(),
            task_statements=pd.DataFrame(tasks_rows),
            task_ratings=pd.DataFrame(rating_rows),
            software_skills=pd.DataFrame(sw_rows or []),
        )

    settings = Settings(
        repo_root=Path(__file__).resolve().parents[1],
        data_dir=tmp_path,
        cache_dir=tmp_path / ".cache",
        rag_index_dir=tmp_path / ".cache" / "rag",
        groq_api_key="",
        llm_cache_enabled=False,
    )

    # 1. All official tasks have valid O*NET ratings
    ds_all = _make_ds(
        [{"O*NET-SOC Code": "99-1000.00", "Title": "Test Analyst", "Task ID": 1, "Task": "Analyze SQL transaction data."}],
        [{"O*NET-SOC Code": "99-1000.00", "Task ID": 1, "Scale ID": "IM", "Scale Name": "Importance", "Category": None, "Data Value": 4.5}],
    )
    p1 = JobEvolutionPipeline(settings=settings, datasets=ds_all, init_rag=False, load_embedder=False)
    r1 = p1.analyze("Test Analyst", confirmed_onet_code="99-1000.00", confirmed_onet_title="Test Analyst")
    assert r1.metadata["onet_rating_coverage"]["pct_official_rated"] == 100.0
    assert r1.metadata["classification_coverage"]["pct_included"] == 100.0
    assert r1.metadata["score_composition"] == "official_only"
    assert r1.metadata["official_only_score"] == r1.overall_score

    # 2 & 14. Classification coverage 100% while O*NET rating coverage 0%
    ds_norat = _make_ds(
        [
            {"O*NET-SOC Code": "99-1000.00", "Title": "Test Analyst", "Task ID": 1, "Task": "Analyze SQL transaction data."},
            {"O*NET-SOC Code": "99-1000.00", "Title": "Test Analyst", "Task ID": 2, "Task": "Repair water pipes."},
        ],
        [],
    )
    p2 = JobEvolutionPipeline(settings=settings, datasets=ds_norat, init_rag=False, load_embedder=False)
    r2 = p2.analyze("Test Analyst", confirmed_onet_code="99-1000.00", confirmed_onet_title="Test Analyst")
    assert r2.metadata["classification_coverage"]["pct_included"] == 100.0
    assert r2.metadata["onet_rating_coverage"]["pct_official_rated"] == 0.0
    assert r2.metadata["onet_rating_coverage"]["official_tasks_total"] == 2
    assert "Equal-weight fallback" in r2.report_html
    assert "unknown" in r2.metadata["onet_rating_coverage"]["source_completeness_note"].lower()
    assert "cannot be independently established" in r2.report_html
    # Small official count (2) must not trigger supplementary task generation
    assert r2.metadata["task_provenance_summary"]["ai_supplementary_tasks"] == 0

    # 3. Partial O*NET ratings (1 of 2 official tasks rated)
    ds_part = _make_ds(
        [
            {"O*NET-SOC Code": "99-1000.00", "Title": "Test Analyst", "Task ID": 1, "Task": "Analyze SQL transaction data."},
            {"O*NET-SOC Code": "99-1000.00", "Title": "Test Analyst", "Task ID": 2, "Task": "Repair water pipes."},
        ],
        [{"O*NET-SOC Code": "99-1000.00", "Task ID": 1, "Scale ID": "IM", "Scale Name": "Importance", "Category": None, "Data Value": 4.0}],
    )
    p3 = JobEvolutionPipeline(settings=settings, datasets=ds_part, init_rag=False, load_embedder=False)
    r3 = p3.analyze("Test Analyst", confirmed_onet_code="99-1000.00", confirmed_onet_title="Test Analyst")
    assert r3.metadata["onet_rating_coverage"]["official_tasks_rated"] == 1
    assert r3.metadata["onet_rating_coverage"]["pct_official_rated"] == 50.0

    # 4 & 11 & 12 & 13. RAG metadata fallback without FAISS/embedder does not override offline rules
    rag_store = ONETRagStore(index_dir=tmp_path / "rag_meta", embedder=None)
    rag_store.ensure_ready(ds_all, rebuild=False)
    p_rag = JobEvolutionPipeline(settings=settings, datasets=ds_all, rag_store=rag_store, init_rag=False, load_embedder=False)
    r_rag = p_rag.analyze("Test Analyst", confirmed_onet_code="99-1000.00", confirmed_onet_title="Test Analyst")
    assert r_rag.metadata["rag_usage"]["metadata_only_fallback"] is True
    assert r_rag.metadata["rag_usage"]["rag_docs_retrieved"] >= 1
    assert r_rag.metadata["rag_usage"]["rag_used_for_classification"] is False
    assert "RAG context:" in r_rag.report_html
    assert "used in classification: No" in r_rag.report_html

    # 5 & 15. Empty datasets: zero division-by-zero, overall_score is None
    ds_empty = ONETDatasets(
        occupation_data=pd.DataFrame(columns=["O*NET-SOC Code", "Title", "Description"]),
        job_titles=pd.DataFrame(),
        task_statements=pd.DataFrame(columns=["O*NET-SOC Code", "Title", "Task ID", "Task"]),
        task_ratings=pd.DataFrame(columns=["O*NET-SOC Code", "Task ID", "Scale ID", "Scale Name", "Category", "Data Value"]),
        software_skills=pd.DataFrame(columns=["O*NET-SOC Code", "Title", "Workplace Example", "Element ID", "Element Name", "Hot Technology", "In Demand"]),
    )
    p_empty = JobEvolutionPipeline(settings=settings, datasets=ds_empty, init_rag=False, load_embedder=False)
    r_empty = p_empty.analyze("Unknown Niche Role", force_custom=True)
    assert r_empty.metadata["official_only_score"] is None
    assert r_empty.metadata["onet_rating_coverage"]["pct_official_rated"] == 0.0
    assert r_empty.overall_score is None
    assert r_empty.metadata["task_provenance_summary"]["offline_template_tasks"] == 0

    from ai_job_analyzer.report import create_report

    # 7 & 8. Blended official vs supplementary score breakdown + rendered HTML disclosure
    blended_df = pd.DataFrame(
        [
            {"Task ID": 1, "Task": "Analyze SQL", "Exposure_Score": 70.0, "Automation_Potential": 4.0, "Human_Dependency": 3.0, "Classification": "AI-augmented", "Exposure_Rank": 1, "Importance": 4.0, "Ratings_Source": "O*NET task_ratings.csv", "Task_Provenance": "O*NET Official Task"},
            {"Task ID": 2, "Task": "Document work", "Exposure_Score": 30.0, "Automation_Potential": 2.0, "Human_Dependency": 4.0, "Classification": "Human-dependent", "Exposure_Rank": 2, "Importance": 1.0, "Ratings_Source": "Equal-weight (LLM supplementary estimate)", "Task_Provenance": "AI-Generated Supplementary Task"},
        ]
    )
    bd = compute_score_breakdown(blended_df)
    assert bd["score_composition"] == "blended"
    assert bd["official_only_score"] == 70.0
    assert bd["blended_score"] == 62.0
    blended_html = create_report(
        role="Test Analyst",
        resolution={"status": "matched", "onet_code": "99-1000.00", "onet_title": "Test Analyst"},
        task_source="O*NET",
        analysis_df=blended_df,
        overall_score=bd["blended_score"],
        skills_df=pd.DataFrame(columns=["Skill", "Category", "Priority", "Source", "Best_User_Match", "Similarity", "Status", "Reason"]),
        careers_df=pd.DataFrame(columns=["Source_Code", "Target_Code", "Career", "Similarity", "Reason"]),
        resources=[],
        user_skills="",
        evidence_summary={"score_breakdown": bd},
    )
    assert "Blended estimate (Official-only score: 70.00/100" in blended_html

    # 9 & 10. Mocked LLM receives RAG context for supplementation when docs exist
    seen_prompts = []

    class _FakeLLM:
        def create(self, **kwargs):
            seen_prompts.append(kwargs["messages"][1]["content"])
            if "Generate up to" in seen_prompts[-1]:
                payload = {"tasks": [{"task_id": 1, "task": "Analyze system metrics."}, {"task_id": 2, "task": "Design workflows."}, {"task_id": 3, "task": "Test outputs."}, {"task_id": 4, "task": "Document results."}]}
            elif "task_signals" in seen_prompts[-1]:
                payload = {"task_signals": [{"task_id": i, "evidence_dimensions": ["digital"], "tool_coverage": 4, "trend_momentum": 4, "judgment_reliance": 3, "rationale": "Grounded."} for i in range(1, 5)]}
            else:
                payload = {"skills": [{"skill": "Systems analysis", "status": "Missing", "reason": "Core"}]}
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))])

    ds_no_tasks = _make_ds([], [])
    rag_no_tasks = ONETRagStore(index_dir=tmp_path / "rag_notasks", embedder=None)
    rag_no_tasks.ensure_ready(ds_no_tasks, rebuild=False)
    llm_cli = LLMClient(settings=settings, client=SimpleNamespace(chat=SimpleNamespace(completions=_FakeLLM())))
    p_supp = JobEvolutionPipeline(settings=settings, datasets=ds_no_tasks, llm_client=llm_cli, rag_store=rag_no_tasks, init_rag=False, load_embedder=False)
    r_supp = p_supp.analyze("Test Analyst", confirmed_onet_code="99-1000.00", confirmed_onet_title="Test Analyst")
    assert r_supp.metadata["rag_usage"]["rag_used_for_supplementation"] is True
    assert r_supp.metadata["rag_usage"]["rag_used_for_classification"] is True
    assert r_supp.metadata["official_only_score"] is None
    assert "Analyze systems." in seen_prompts[0]
    assert "used in classification: Yes; used in supplementation: Yes" in r_supp.report_html
