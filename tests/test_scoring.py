"""Unit tests for deterministic AI exposure scoring, missing-value handling, and classification."""

import math
import pandas as pd

from ai_job_analyzer.scoring import (
    calculate_exposure_scores,
    classify_task,
    compute_task_exposure_score,
    parse_signal,
)


def test_formula_boundaries():
    assert compute_task_exposure_score(1, 1, 5) == 0.0
    assert compute_task_exposure_score(5, 5, 1) == 100.0


def test_formula_intermediate():
    # T=3, M=3, J=3 -> 25 * (0.5*2 + 0.3*2 + 0.2*2) = 25 * 2.0 = 50.0
    assert compute_task_exposure_score(3, 3, 3) == 50.0
    # T=4, M=2, J=2 -> 25 * (0.5*3 + 0.3*1 + 0.2*3) = 25 * (1.5+0.3+0.6) = 60.0
    assert compute_task_exposure_score(4, 2, 2) == 60.0


def test_clamping_and_missing_invalid_values():
    # Valid finite out-of-range numeric values are clamped to [1.0, 5.0]
    assert parse_signal(0) == 1.0
    assert parse_signal(-10) == 1.0
    assert parse_signal(99) == 5.0
    assert compute_task_exposure_score(10, 10, -3) == 100.0

    # Missing/non-finite/non-numeric values return NaN (never silently converted to 3.0)
    assert math.isnan(parse_signal(float("nan")))
    assert math.isnan(parse_signal(float("inf")))
    assert math.isnan(parse_signal(float("-inf")))
    assert math.isnan(parse_signal(None))
    assert math.isnan(parse_signal("not-a-number"))
    assert math.isnan(parse_signal(True))
    assert math.isnan(compute_task_exposure_score(float("nan"), 3, 3))
    assert math.isnan(compute_task_exposure_score(3, None, 3))


def test_classification_thresholds():
    assert classify_task(4.0, 2.0) == "Highly Automatable"
    assert classify_task(5.0, 1.0) == "Highly Automatable"
    assert classify_task(4.0, 4.0) == "Human-dependent"
    assert classify_task(2.0, 4.0) == "Human-dependent"
    assert classify_task(3.0, 3.0) == "AI-augmented"
    assert classify_task(4.0, 3.0) == "AI-augmented"
    assert classify_task(float("nan"), 3.0) == "Insufficient evidence"


def test_importance_weighted_aggregation_and_insufficient_evidence():
    tasks = pd.DataFrame(
        [
            {"Task ID": 1, "Task": "High importance task", "Importance": 4.0},
            {"Task ID": 2, "Task": "Low importance task", "Importance": 1.0},
            {"Task ID": 3, "Task": "Missing signal task", "Importance": 5.0},
        ]
    )
    signals = pd.DataFrame(
        [
            {"Task ID": 1, "tool_coverage": 5, "trend_momentum": 5, "judgment_reliance": 1, "rationale": "LLM", "Signal_Status": "LLM"},
            {"Task ID": 2, "tool_coverage": 1, "trend_momentum": 1, "judgment_reliance": 5, "rationale": "LLM", "Signal_Status": "LLM"},
            {"Task ID": 3, "tool_coverage": float("nan"), "trend_momentum": 3, "judgment_reliance": 3, "rationale": "LLM", "Signal_Status": "LLM"},
        ]
    )
    df, overall = calculate_exposure_scores(tasks, signals)
    # Task 3 is excluded from aggregation; weighted over Tasks 1 & 2: (100*4 + 0*1) / 5 = 80.0
    assert overall == 80.0
    t3 = df[df["Task ID"] == 3].iloc[0]
    assert math.isnan(t3["Exposure_Score"])
    assert t3["Classification"] == "Insufficient evidence"
    assert t3["Score_Status"] == "Insufficient evidence"

    # Missing Importance column -> equal weight mean over valid tasks = 50.0
    tasks_no_imp = tasks.drop(columns=["Importance"])
    _, overall_eq = calculate_exposure_scores(tasks_no_imp, signals)
    assert overall_eq == 50.0

    # All tasks missing signals -> overall_score is None
    all_bad_signals = pd.DataFrame(
        [{"Task ID": 1, "tool_coverage": None, "trend_momentum": None, "judgment_reliance": None}]
    )
    _, overall_none = calculate_exposure_scores(tasks.head(1), all_bad_signals)
    assert overall_none is None


def test_fallback_tiers_match_formula_and_report_documentation():
    from ai_job_analyzer.task_analysis import FALLBACK_RUBRIC_TIERS, get_fallback_tier_summary
    from ai_job_analyzer.report import create_report

    assert compute_task_exposure_score(2, 2, 4) == 25.0
    assert compute_task_exposure_score(3, 3, 3) == 50.0
    assert compute_task_exposure_score(4, 4, 3) == 70.0

    scores = [t["exposure_score"] for t in FALLBACK_RUBRIC_TIERS]
    assert scores == [25.0, 50.0, 70.0]
    summary = get_fallback_tier_summary()
    assert summary == "25.0 / 50.0 / 70.0"

    tasks = pd.DataFrame([{"Task ID": 1, "Task": "Repair water pipes", "Importance": 4.0}])
    sigs = pd.DataFrame([{"Task ID": 1, "tool_coverage": 2, "trend_momentum": 2, "judgment_reliance": 4, "Signal_Status": "Fallback", "rationale": "tier"}])
    scored, overall = calculate_exposure_scores(tasks, sigs)
    html_out = create_report(
        role="Plumber",
        resolution={"status": "matched", "onet_code": "47-2152.00", "onet_title": "Plumbers, Pipefitters, and Steamfitters"},
        task_source="O*NET",
        analysis_df=scored,
        overall_score=overall,
        skills_df=pd.DataFrame(columns=["Skill", "Category", "Priority", "Source", "Best_User_Match", "Similarity", "Status", "Reason"]),
        careers_df=pd.DataFrame(columns=["Source_Code", "Target_Code", "Career", "Similarity", "Reason"]),
        resources=[],
        user_skills="",
    )
    assert "25.0 / 50.0 / 70.0 tiers" in html_out
    assert "30.0 / 50.0 / 70.0" not in html_out


def test_task_evidence_classifier_and_insufficient_evidence():
    from ai_job_analyzer.task_analysis import _deterministic_signal_fallback, classify_task_evidence

    c1 = classify_task_evidence("Cut, thread, or hammer pipes to specifications")
    assert c1["physical"] and not c1["digital"]

    c2 = classify_task_evidence("Select pipe sizes and related materials according to specifications")
    assert c2["judgment"] and not c2["digital"]

    c3 = classify_task_evidence("Review blueprints, building codes, or specifications")
    assert c3["judgment"] and not c3["digital"]

    c4 = classify_task_evidence("Assemble pipe sections and fittings")
    assert c4["physical"] and not c4["digital"]

    c5 = classify_task_evidence("Install pipe assemblies using hand or power tools")
    assert c5["physical"] and not c5["digital"]

    c6 = classify_task_evidence("Clean and manipulate raw data")
    assert c6["digital"] and not c6["physical"]

    c7 = classify_task_evidence("Analyze data-driven business performance")
    assert c7["digital"] and not c7["physical"]

    c8 = classify_task_evidence("Assemble pipe fittings and compile digital inspection report")
    assert c8["physical"] and c8["digital"]

    c9 = classify_task_evidence("Perform miscellaneous duties as assigned")
    assert not c9["digital"] and not c9["physical"] and not c9["judgment"]

    tasks = pd.DataFrame(
        [
            {"Task ID": 1, "Task": "Cut, thread, or hammer pipes to specifications", "Importance": 4.0},
            {"Task ID": 2, "Task": "Clean and manipulate raw data", "Importance": 4.0},
            {"Task ID": 3, "Task": "Perform miscellaneous duties as assigned", "Importance": 4.0},
        ]
    )
    sigs = _deterministic_signal_fallback(tasks)
    scored, overall = calculate_exposure_scores(tasks, sigs)
    by_id = scored.set_index("Task ID")
    assert by_id.loc[1, "Exposure_Score"] == 25.0
    assert by_id.loc[2, "Exposure_Score"] == 70.0
    assert math.isnan(by_id.loc[3, "Exposure_Score"])
    assert by_id.loc[3, "Classification"] == "Insufficient evidence"
    assert overall == 47.5  # average of 25.0 and 70.0, excluding insufficient-evidence task 3


def test_five_occupation_contextual_evidence_and_no_generic_false_positives():
    from ai_job_analyzer.task_analysis import _deterministic_signal_fallback, classify_task_evidence

    # Negative generic-noun tests: pipe, plumbing, construction, equipment, inspect, maintain, monitor, review, read
    for txt in [
        "Maintain daily inspection logs.",
        "Inspect proposals for compliance.",
        "Monitor quality assurance programs.",
        "Review and interpret plans and blueprints.",
        "Issue construction permits.",
        "Read pipe specifications and plumbing codes.",
    ]:
        ev = classify_task_evidence(txt)
        assert not ev["physical"], f"False physical evidence on: {txt} -> {ev}"

    # 1. Plumber
    assert classify_task_evidence("Cut, thread, and hammer pipes.")["physical"]
    assert classify_task_evidence("Assemble pipe sections.")["physical"]
    sel = classify_task_evidence("Select pipe sizes and materials according to specifications.")
    assert sel["judgment"] and not sel["physical"]
    sup = classify_task_evidence("Direct helpers.")
    assert sup["communication"] and not sup["physical"]
    mrk = classify_task_evidence("Locate and mark pipe installations.")
    assert mrk["measurement"] and not mrk["physical"]

    # 2. Construction Inspector
    ci_tasks = [
        "Inspect bridges, buildings, wiring, plumbing and other structures for safety and code compliance.",
        "Maintain daily inspection logs.",
        "Review and interpret plans and blueprints.",
        "Issue construction permits.",
        "Confer with owners and authorities to explain regulations or recommend remedial actions.",
    ]
    for t in ci_tasks:
        ev = classify_task_evidence(t)
        assert not ev["physical"], f"Construction Inspector false physical: {t}"
        assert any(ev.values()), f"Construction Inspector missed evidence: {t}"
    assert classify_task_evidence(ci_tasks[0])["judgment"]
    assert classify_task_evidence(ci_tasks[1])["administration"]
    assert classify_task_evidence(ci_tasks[4])["communication"]

    # 3. Actuary
    act_tasks = [
        "Analyze statistical information to estimate mortality and accident rates.",
        "Construct probability tables.",
        "Analyze data to determine premiums and liabilities.",
        "Design and review insurance and pension plans.",
        "Advise clients.",
        "Collaborate with programmers and underwriters.",
        "Determine company policy and explain technical matters.",
        "Help financial institutions manage risks.",
    ]
    act_df = pd.DataFrame([{"Task ID": i + 1, "Task": t, "Importance": 4.0} for i, t in enumerate(act_tasks)])
    act_sigs = _deterministic_signal_fallback(act_df)
    assert not (act_sigs["Signal_Status"] == "Insufficient evidence").any()
    assert classify_task_evidence(act_tasks[4])["communication"]
    assert classify_task_evidence(act_tasks[5])["communication"]
    assert classify_task_evidence(act_tasks[6])["judgment"] and classify_task_evidence(act_tasks[6])["communication"]
    assert classify_task_evidence(act_tasks[7])["judgment"]

    # 4. Medical and Clinical Laboratory Technologist
    med_tasks = [
        "Analyze laboratory findings for accuracy.",
        "Conduct chemical analysis of body fluids.",
        "Enter clinical results into computers.",
        "Analyze biological samples.",
        "Operate, calibrate and maintain laboratory equipment.",
        "Establish quality assurance programs.",
        "Collect and study blood samples using microscopic techniques.",
    ]
    med_df = pd.DataFrame([{"Task ID": i + 1, "Task": t, "Importance": 4.0} for i, t in enumerate(med_tasks)])
    med_sigs = _deterministic_signal_fallback(med_df)
    assert not (med_sigs["Signal_Status"] == "Insufficient evidence").any()
    chem = classify_task_evidence("Conduct chemical analysis of body fluids.")
    assert chem["physical"] and not chem["digital"]
    comp = classify_task_evidence("Enter clinical results into computers.")
    assert comp["digital"] and comp["administration"]
    qa = classify_task_evidence("Establish quality assurance programs.")
    assert qa["judgment"] and qa["measurement"]
    blood = classify_task_evidence("Collect and study blood samples using microscopic techniques.")
    assert blood["physical"] and blood["measurement"]

    # 5. Urban and Regional Planner
    urb_tasks = [
        "Prepare reports using land-use data and geographic maps.",
        "Advise planning officials on project feasibility.",
        "Evaluate infrastructure proposals for environmental impact.",
        "Design and administer government plans and policies.",
        "Recommend approval, denial or conditional approval.",
        "Discuss project purposes with planning officials.",
        "Mediate community disputes.",
        "Hold public meetings with stakeholders.",
    ]
    urb_df = pd.DataFrame([{"Task ID": i + 1, "Task": t, "Importance": 4.0} for i, t in enumerate(urb_tasks)])
    urb_sigs = _deterministic_signal_fallback(urb_df)
    assert not (urb_sigs["Signal_Status"] == "Insufficient evidence").any()
    assert classify_task_evidence(urb_tasks[0])["digital"]
    assert classify_task_evidence(urb_tasks[4])["judgment"]
    assert classify_task_evidence(urb_tasks[6])["communication"]
    assert classify_task_evidence(urb_tasks[7])["communication"]


def test_mixed_laboratory_equipment_vs_digital_tasks():
    from ai_job_analyzer.task_analysis import _deterministic_signal_fallback, classify_task_evidence

    cases = [
        (
            "Operate, calibrate, or maintain equipment used in quantitative or qualitative analysis, "
            "such as spectrophotometers, calorimeters, flame photometers, or computer-controlled analyzers.",
            50.0,
            {"physical", "digital", "measurement"},
        ),
        ("Operate and calibrate computer-controlled laboratory analyzers.", 50.0, {"physical", "digital", "measurement"}),
        ("Analyze laboratory results using statistical software.", 70.0, {"digital"}),
        ("Enter laboratory findings into a computer.", 70.0, {"digital", "administration"}),
        ("Collect blood samples and examine them under a microscope.", 25.0, {"physical", "measurement"}),
        ("Maintain laboratory equipment and document maintenance records.", 25.0, {"physical", "administration"}),
        ("Analyze chemical samples using laboratory instruments.", 25.0, {"physical", "measurement"}),
        ("Analyze customer transaction data and build SQL dashboards.", 70.0, {"digital"}),
    ]
    tasks_df = pd.DataFrame(
        [{"Task ID": i + 1, "Task": t, "Importance": 4.0} for i, (t, _, _) in enumerate(cases)]
    )
    sigs = _deterministic_signal_fallback(tasks_df)
    scored, _ = calculate_exposure_scores(tasks_df, sigs)
    by_id = scored.set_index("Task ID")

    for i, (task_text, expected_score, expected_dims) in enumerate(cases, start=1):
        ev = classify_task_evidence(task_text)
        active_dims = {k for k, v in ev.items() if v}
        assert expected_dims.issubset(active_dims), f"Task {i} missing {expected_dims - active_dims}: {ev}"
        if expected_score == 70.0:
            assert not ev["physical"], f"Digital task {i} must not trigger physical: {ev}"
        assert by_id.loc[i, "Exposure_Score"] == expected_score, f"Task {i} score mismatch"


def test_seven_dimension_teacher_research_supervision_and_measurement():
    from ai_job_analyzer.task_analysis import _deterministic_signal_fallback, classify_task_evidence

    # Engineering Teachers, Postsecondary (25-1032.00) actual O*NET tasks
    teacher_tasks = [
        "Prepare and deliver lectures to undergraduate or graduate students on topics such as linear algebra, differential equations, and discrete mathematics.",
        "Keep abreast of developments in the field by reading current literature, talking with colleagues, and participating in professional conferences.",
        "Conduct research in a particular field of knowledge and publish findings in professional journals, books, or electronic media.",
        "Prepare course materials, such as syllabi, homework assignments, and handouts.",
        "Initiate, facilitate, and moderate class discussions.",
        "Evaluate and grade students' class work, laboratory work, assignments, and papers.",
        "Supervise undergraduate or graduate teaching, internship, and research work.",
        "Supervise students' laboratory work.",
    ]
    tdf = pd.DataFrame([{"Task ID": i + 1, "Task": t, "Importance": 4.0} for i, t in enumerate(teacher_tasks)])
    sigs = _deterministic_signal_fallback(tdf)
    scored, overall = calculate_exposure_scores(tdf, sigs)
    assert not (sigs["Signal_Status"] == "Insufficient evidence").any()
    assert overall is not None and 25.0 <= overall <= 50.0
    assert scored["Included_In_Aggregate"].all()

    # Specific contextual rules
    lit = classify_task_evidence("Read professional literature.")
    assert lit["research"] and not lit["physical"] and not lit["digital"]

    sup = classify_task_evidence("Direct helpers engaged in pipe cutting, preassembly, or installation of plumbing systems.")
    assert sup["communication"] and not sup["physical"]

    sql = classify_task_evidence("Analyze SQL transaction data.")
    assert sql["digital"] and not sql["physical"]

    meas = classify_task_evidence("Locate and mark pipe installations using measuring instruments.")
    assert meas["measurement"] and not meas["physical"]


def test_bi_analyst_eight_tasks_and_noun_false_positive_prevention():
    from ai_job_analyzer.task_analysis import _deterministic_signal_fallback, classify_task_evidence

    bi_tasks = [
        "Provide technical support for existing reports, dashboards, or other tools.",
        "Maintain or update business intelligence tools, databases, dashboards, systems, or methods.",
        "Identify and analyze industry or geographic trends with business strategy implications.",
        "Document specifications for business intelligence or information technology reports, dashboards, or other outputs.",
        "Collect business intelligence data from available industry reports, public information, field reports, or purchased sources.",
        "Manage timely flow of business intelligence information to users.",
        "Generate standard or custom reports summarizing business, financial, or economic data for review by executives, managers, clients, and other stakeholders.",
        "Conduct or coordinate tests to ensure that intelligence is consistent with defined needs.",
    ]
    df = pd.DataFrame([{"Task ID": i + 1, "Task": t, "Importance": 4.0} for i, t in enumerate(bi_tasks)])
    sigs = _deterministic_signal_fallback(df)
    scored, _ = calculate_exposure_scores(df, sigs)
    by_id = scored.set_index("Task ID")

    # Task 1 & 2: digital system support / maintenance
    assert by_id.loc[1, "Evidence_Dimensions"] == "digital"
    assert "technical support" in by_id.loc[1, "rationale"]
    assert by_id.loc[2, "Evidence_Dimensions"] == "digital"
    # Task 3: mixed analytical + strategic judgment + research (50.0)
    assert by_id.loc[3, "Exposure_Score"] == 50.0
    assert set(by_id.loc[3, "Evidence_Dimensions"].split(", ")) == {"digital", "judgment", "research"}
    # Task 4: specification documentation (not digital-dominant 70.0)
    assert by_id.loc[4, "Exposure_Score"] < 70.0
    assert not classify_task_evidence(bi_tasks[3])["digital"]
    # Task 5: source gathering / research (not digital-dominant 70.0)
    assert by_id.loc[5, "Exposure_Score"] < 70.0
    assert classify_task_evidence(bi_tasks[4])["research"]
    # Task 6: administration
    assert by_id.loc[6, "Evidence_Dimensions"] == "administration"
    # Task 7: digital + administration, no false communication from stakeholder nouns
    assert not classify_task_evidence(bi_tasks[6])["communication"]
    assert by_id.loc[7, "Exposure_Score"] == 70.0
    # Task 8: measurement + judgment + administration (50.0, not low 25.0)
    assert by_id.loc[8, "Exposure_Score"] == 50.0
    assert classify_task_evidence(bi_tasks[7])["measurement"] and classify_task_evidence(bi_tasks[7])["judgment"]

    # False-positive prevention
    assert not classify_task_evidence("Generate reports for review by stakeholders.")["communication"]
    assert not classify_task_evidence("Document specifications for dashboards.")["digital"]
    lab_ev = classify_task_evidence("Maintain laboratory equipment and document maintenance records.")
    assert lab_ev["physical"] and lab_ev["administration"] and not lab_ev["digital"]
    stu_ev = classify_task_evidence("Evaluate students' assignments.")
    assert stu_ev["judgment"] and not stu_ev["communication"]
    assert classify_task_evidence("Analyze data using statistical software.")["digital"]

    # False-negative prevention
    assert classify_task_evidence("Evaluate results against defined requirements.")["judgment"]
    qual_ev = classify_task_evidence("Coordinate tests to verify data quality.")
    assert qual_ev["measurement"] and qual_ev["administration"] and qual_ev["judgment"]
    strat_ev = classify_task_evidence("Interpret industry trends and recommend business strategy.")
    assert strat_ev["judgment"] and strat_ev["research"]
    gath_ev = classify_task_evidence("Gather and evaluate information from public sources.")
    assert gath_ev["research"] and gath_ev["judgment"]
