"""Corpus-wide integrity, matching, 10-sector skill intelligence, and report tests."""

from pathlib import Path
import pandas as pd
import pytest

from ai_job_analyzer.config import get_settings
from ai_job_analyzer.data_loader import get_onet_tasks_with_ratings, load_onet_datasets
from ai_job_analyzer.matcher import resolve_job_title
from ai_job_analyzer.pipeline import JobEvolutionPipeline
from ai_job_analyzer.skills import analyze_skill_gaps


@pytest.fixture(scope="module")
def real_datasets():
    return load_onet_datasets(get_settings().data_dir)


def test_dataset_integrity_and_official_skills_knowledge(real_datasets):
    assert len(real_datasets.occupation_data) == 1016
    assert len(real_datasets.job_titles) == 54269
    assert len(real_datasets.task_statements) == 18838
    assert len(real_datasets.task_ratings) == 165780
    assert len(real_datasets.software_skills) == 31821
    assert real_datasets.has_skills_dataset
    assert real_datasets.has_knowledge_dataset


def test_corpus_wide_canonical_matching_and_single_token_ambiguity(real_datasets):
    top1 = 0
    top3 = 0
    total = len(real_datasets.occupation_data)
    for _, row in real_datasets.occupation_data.iterrows():
        code = row["O*NET-SOC Code"]
        res = resolve_job_title(row["Title"], real_datasets)
        if res["onet_code"] == code:
            top1 += 1
        if code in [c["onet_code"] for c in res["candidates"]]:
            top3 += 1

    assert top1 / total >= 0.995
    assert top3 / total >= 0.999

    for single in ("Engineer", "Analyst", "Manager", "Nurse"):
        r = resolve_job_title(single, real_datasets)
        assert r["needs_confirmation"] is True


def test_office_software_never_core_and_distinct_10_sector_profiles(real_datasets):
    office_tools = {
        "Microsoft Outlook", "Microsoft PowerPoint", "Microsoft Excel",
        "Microsoft Word", "Microsoft Office software",
    }
    sector_codes = [
        ("Engineering", "17-2051.00"),
        ("Software & IT", "15-1252.00"),
        ("Data & Analytics", "15-2051.01"),
        ("Business & Finance", "13-2051.00"),
        ("Healthcare", "29-1141.00"),
        ("Education", "25-2031.00"),
        ("Manufacturing", "51-4041.00"),
        ("Construction", "47-2152.00"),
        ("Creative", "27-1024.00"),
        ("Service", "35-1011.00"),
    ]

    profiles: dict[str, list[str]] = {}
    for sector, code in sector_codes:
        tasks_df = get_onet_tasks_with_ratings(real_datasets, code, max_tasks=8)
        assert not tasks_df.empty, f"{sector} ({code}) missing tasks"
        assert (tasks_df["Task"].str.len() > 5).all()

        skills_df, _ = analyze_skill_gaps(
            role=sector,
            task_df=tasks_df,
            user_skills_text="",
            datasets=real_datasets,
            onet_code=code,
        )
        assert not skills_df.empty
        assert (skills_df["Status"] == "Not provided").all()

        # Office productivity tools must never be classified as Core
        core_skills = set(skills_df[skills_df["Priority"] == "Core"]["Skill"])
        assert not (core_skills & office_tools), f"Office tool marked Core in {sector}: {core_skills}"

        profiles[sector] = skills_df["Skill"].tolist()

    # Changing occupation must change the skill profile
    assert profiles["Engineering"] != profiles["Healthcare"]
    assert profiles["Software & IT"] != profiles["Construction"]


def test_skill_alias_matching_prevents_false_missing(real_datasets):
    # 1. BI Analyst with SQL & AWS
    tasks_bi = get_onet_tasks_with_ratings(real_datasets, "15-2051.01", max_tasks=8)
    skills_bi, _ = analyze_skill_gaps(
        role="Business Intelligence Analysts",
        task_df=tasks_bi,
        user_skills_text="SQL, AWS",
        datasets=real_datasets,
        onet_code="15-2051.01",
    )
    matched_bi = set(skills_bi[skills_bi["Status"] == "Have"]["Skill"])
    assert "Amazon Web Services AWS software" in matched_bi
    assert any("sql" in s.lower() or "structured query language" in s.lower() for s in matched_bi)

    # 2. Software Developer full-catalogue matching: Python, AWS, SQL, Docker, GitHub
    tasks_dev = get_onet_tasks_with_ratings(real_datasets, "15-1252.00", max_tasks=8)
    skills_dev, _ = analyze_skill_gaps(
        role="Software Developers",
        task_df=tasks_dev,
        user_skills_text="Python, AWS, SQL, Docker, GitHub",
        datasets=real_datasets,
        onet_code="15-1252.00",
    )
    matched_dev_lower = {s.lower() for s in skills_dev[skills_dev["Status"] == "Have"]["Skill"]}
    for expected in ("python", "docker", "github"):
        assert expected in matched_dev_lower, f"{expected} missing from {matched_dev_lower}"
    assert any("aws" in s or "amazon web services" in s for s in matched_dev_lower)
    assert any("sql" in s or "structured query language" in s for s in matched_dev_lower)
    assert "Category" in skills_dev.columns


def test_report_does_not_truncate_tasks_or_fake_personalized_gap(tmp_path: Path, real_datasets):
    settings = get_settings()
    pipeline = JobEvolutionPipeline(
        settings=settings,
        datasets=real_datasets,
        init_rag=False,
        load_embedder=False,
    )
    res = pipeline.analyze(
        job_role="Civil Engineers",
        current_skills="",
        confirmed_onet_code="17-2051.00",
        confirmed_onet_title="Civil Engineers",
    )
    assert "personalized skill-gap assessment cannot yet be completed" in res.report_html
    # Verify full task text appears without '...' truncation
    longest_task = max(res.analysis_df["Task"].tolist(), key=len)
    assert longest_task[:80] in res.report_html
    assert (longest_task[:112] + "...") not in res.report_html
