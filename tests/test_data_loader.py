"""Unit tests for O*NET data loading, deduplication, and task_ratings joins."""

from pathlib import Path
import pandas as pd

from ai_job_analyzer.data_loader import (
    ONETDatasets,
    extract_task_ratings_for_occupation,
    get_onet_tasks_with_ratings,
    load_onet_datasets,
)


def test_load_missing_directory_returns_empty_frames(tmp_path: Path):
    ds = load_onet_datasets(tmp_path)
    assert ds.occupation_data.empty
    assert ds.job_titles.empty
    assert ds.task_statements.empty
    assert ds.task_ratings.empty
    assert ds.software_skills.empty
    assert ds.available_files["occupation_data.csv"] is False


def test_task_ratings_join_and_deduplication():
    tasks = pd.DataFrame(
        [
            {"O*NET-SOC Code": "15-2051.00", "Title": "Data Scientists", "Task ID": 10, "Task": "Analyze data"},
            {"O*NET-SOC Code": "15-2051.00", "Title": "Data Scientists", "Task ID": 10, "Task": "Analyze data"},  # dup
            {"O*NET-SOC Code": "15-2051.00", "Title": "Data Scientists", "Task ID": 20, "Task": "Present results"},
        ]
    )
    ratings = pd.DataFrame(
        [
            {"O*NET-SOC Code": "15-2051.00", "Task ID": 10, "Scale ID": "IM", "Scale Name": "Importance", "Category": None, "Data Value": 4.5},
            {"O*NET-SOC Code": "15-2051.00", "Task ID": 10, "Scale ID": "RT", "Scale Name": "Relevance", "Category": None, "Data Value": 85.0},
            {"O*NET-SOC Code": "15-2051.00", "Task ID": 10, "Scale ID": "FT", "Scale Name": "Frequency", "Category": 6, "Data Value": 50.0},
            {"O*NET-SOC Code": "15-2051.00", "Task ID": 10, "Scale ID": "FT", "Scale Name": "Frequency", "Category": 4, "Data Value": 50.0},
            {"O*NET-SOC Code": "15-2051.00", "Task ID": 20, "Scale ID": "IM", "Scale Name": "Importance", "Category": None, "Data Value": 3.0},
        ]
    )
    ds = ONETDatasets(
        occupation_data=pd.DataFrame(),
        job_titles=pd.DataFrame(),
        task_statements=tasks,
        task_ratings=ratings,
        software_skills=pd.DataFrame(),
    )

    extracted = extract_task_ratings_for_occupation(ratings, "15-2051.00")
    assert len(extracted) == 2
    t10 = extracted[extracted["Task ID"] == 10].iloc[0]
    assert t10["Importance"] == 4.5
    assert t10["Frequency"] == 5.0  # (6*50 + 4*50)/100

    joined = get_onet_tasks_with_ratings(ds, "15-2051.00", max_tasks=8)
    assert len(joined) == 2  # duplicate Task ID 10 removed
    assert joined.iloc[0]["Task ID"] == 10  # higher priority first
    assert joined.iloc[0]["Ratings_Source"] == "O*NET task_ratings.csv"


def test_invalid_occupation_code_returns_empty():
    ds = ONETDatasets(
        occupation_data=pd.DataFrame(),
        job_titles=pd.DataFrame(),
        task_statements=pd.DataFrame(columns=["O*NET-SOC Code", "Title", "Task ID", "Task"]),
        task_ratings=pd.DataFrame(columns=["O*NET-SOC Code", "Task ID", "Scale ID", "Scale Name", "Category", "Data Value"]),
        software_skills=pd.DataFrame(),
    )
    assert get_onet_tasks_with_ratings(ds, "99-9999.00").empty
