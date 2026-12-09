"""O*NET dataset loading, normalization, and task-rating aggregation."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

EXPECTED_OCCUPATION_COLS = ["O*NET-SOC Code", "Title", "Description"]
EXPECTED_JOB_TITLE_COLS = ["O*NET-SOC Code", "Title", "Job Title", "Short Title"]
EXPECTED_TASK_STATEMENT_COLS = ["O*NET-SOC Code", "Title", "Task ID", "Task"]
EXPECTED_TASK_RATING_COLS = [
    "O*NET-SOC Code",
    "Task ID",
    "Scale ID",
    "Scale Name",
    "Category",
    "Data Value",
]
EXPECTED_SOFTWARE_SKILL_COLS = [
    "O*NET-SOC Code",
    "Title",
    "Workplace Example",
    "Element ID",
    "Element Name",
    "Hot Technology",
    "In Demand",
]


def normalize_text(text: object) -> str:
    """Lowercase, strip punctuation, and collapse whitespace for matching."""
    if text is None or (isinstance(text, float) and np.isnan(text)):
        return ""
    cleaned = str(text).lower().strip()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def _safe_read_csv(
    path: Path,
    required_cols: Iterable[str],
    sep: str = ",",
) -> pd.DataFrame:
    """Read a CSV/TSV file safely; return empty DataFrame with expected columns if missing."""
    required = list(required_cols)
    if not path.exists():
        logger.warning("Dataset file not found: %s", path)
        return pd.DataFrame(columns=required)

    try:
        df = pd.read_csv(path, sep=sep, low_memory=False)
    except Exception as exc:
        logger.error("Failed to read dataset %s: %s", path, exc)
        return pd.DataFrame(columns=required)

    missing = [col for col in required if col not in df.columns]
    if missing:
        logger.warning("Dataset %s missing expected columns: %s", path.name, missing)
        for col in missing:
            df[col] = ""

    return df


@dataclass
class ONETDatasets:
    """Container for loaded O*NET datasets and coverage metadata."""

    occupation_data: pd.DataFrame
    job_titles: pd.DataFrame
    task_statements: pd.DataFrame
    task_ratings: pd.DataFrame
    software_skills: pd.DataFrame
    skills: pd.DataFrame = field(default_factory=pd.DataFrame)
    knowledge: pd.DataFrame = field(default_factory=pd.DataFrame)
    available_files: dict[str, bool] = field(default_factory=dict)

    @property
    def has_skills_dataset(self) -> bool:
        return not self.skills.empty

    @property
    def has_knowledge_dataset(self) -> bool:
        return not self.knowledge.empty


def _load_optional_onet_table(data_dir: Path, stem: str) -> tuple[pd.DataFrame, bool]:
    """Load optional O*NET Skills/Knowledge dataset if present (.csv or .txt)."""
    for suffix, sep in [(".csv", ","), (".txt", "\t")]:
        candidate = data_dir / f"{stem}{suffix}"
        if candidate.exists():
            df = _safe_read_csv(
                candidate,
                ["O*NET-SOC Code", "Element Name", "Scale ID", "Data Value"],
                sep=sep,
            )
            return df, not df.empty
    return pd.DataFrame(), False


def load_onet_datasets(data_dir: Path) -> ONETDatasets:
    """Load all available O*NET CSV datasets from data_dir."""
    occ_path = data_dir / "occupation_data.csv"
    titles_path = data_dir / "job_titles.csv"
    tasks_path = data_dir / "task_statements.csv"
    ratings_path = data_dir / "task_ratings.csv"
    software_path = data_dir / "software_skills.csv"

    occupation_data = _safe_read_csv(occ_path, EXPECTED_OCCUPATION_COLS)
    job_titles = _safe_read_csv(titles_path, EXPECTED_JOB_TITLE_COLS)
    task_statements = _safe_read_csv(tasks_path, EXPECTED_TASK_STATEMENT_COLS)
    task_ratings = _safe_read_csv(ratings_path, EXPECTED_TASK_RATING_COLS)
    software_skills = _safe_read_csv(software_path, EXPECTED_SOFTWARE_SKILL_COLS)

    if not job_titles.empty:
        for col in ["Job Title", "Title", "Short Title", "O*NET-SOC Code"]:
            if col in job_titles.columns:
                job_titles[col] = job_titles[col].fillna("").astype(str)
        job_titles["__normalized_job_title"] = job_titles["Job Title"].map(normalize_text)
        job_titles["__normalized_title"] = job_titles["Title"].map(normalize_text)
        job_titles["__normalized_short_title"] = job_titles["Short Title"].map(normalize_text)

    if not occupation_data.empty:
        occupation_data["O*NET-SOC Code"] = occupation_data["O*NET-SOC Code"].astype(str)
        occupation_data["Title"] = occupation_data["Title"].fillna("").astype(str)
        occupation_data["Description"] = occupation_data["Description"].fillna("").astype(str)

    if not task_statements.empty:
        task_statements["O*NET-SOC Code"] = task_statements["O*NET-SOC Code"].astype(str)
        task_statements["Task"] = task_statements["Task"].fillna("").astype(str)

    skills_df, has_skills = _load_optional_onet_table(data_dir, "skills")
    if not has_skills:
        skills_df, has_skills = _load_optional_onet_table(data_dir, "Skills")

    knowledge_df, has_knowledge = _load_optional_onet_table(data_dir, "knowledge")
    if not has_knowledge:
        knowledge_df, has_knowledge = _load_optional_onet_table(data_dir, "Knowledge")

    available_files = {
        "occupation_data.csv": occ_path.exists() and not occupation_data.empty,
        "job_titles.csv": titles_path.exists() and not job_titles.empty,
        "task_statements.csv": tasks_path.exists() and not task_statements.empty,
        "task_ratings.csv": ratings_path.exists() and not task_ratings.empty,
        "software_skills.csv": software_path.exists() and not software_skills.empty,
        "skills": has_skills,
        "knowledge": has_knowledge,
    }

    return ONETDatasets(
        occupation_data=occupation_data,
        job_titles=job_titles,
        task_statements=task_statements,
        task_ratings=task_ratings,
        software_skills=software_skills,
        skills=skills_df,
        knowledge=knowledge_df,
        available_files=available_files,
    )


def _min_max_norm(series: pd.Series) -> pd.Series:
    """Normalize a numeric series to [0, 1], returning 0.5 when constant."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.dropna().empty:
        return pd.Series(0.5, index=series.index, dtype=float)
    min_v = numeric.min()
    max_v = numeric.max()
    if np.isclose(max_v, min_v):
        return pd.Series(0.5, index=series.index, dtype=float)
    return ((numeric - min_v) / (max_v - min_v)).fillna(0.5)


def extract_task_ratings_for_occupation(
    task_ratings_df: pd.DataFrame,
    onet_code: str,
) -> pd.DataFrame:
    """
    Extract Importance (IM), Relevance (RT), and weighted Frequency (FT) per Task ID.

    Matches the methodology from notebook Cells 23-24:
    - IM: Data Value on Scale ID == 'IM' (or Scale Name containing 'Importance')
    - RT: Data Value on Scale ID == 'RT' (or Scale Name containing 'Relevance')
    - FT: sum(Category * Data Value) / 100 across categories 1-7
    - Task_Priority: 0.5 * norm(IM) + 0.3 * norm(RT) + 0.2 * norm(FT)
    """
    empty_cols = ["Task ID", "Importance", "Relevance", "Frequency", "Task_Priority"]
    if task_ratings_df.empty or not onet_code:
        return pd.DataFrame(columns=empty_cols)

    occ_ratings = task_ratings_df[
        task_ratings_df["O*NET-SOC Code"].astype(str) == str(onet_code)
    ].copy()
    if occ_ratings.empty:
        return pd.DataFrame(columns=empty_cols)

    occ_ratings["Task ID"] = pd.to_numeric(occ_ratings["Task ID"], errors="coerce")
    occ_ratings["Data Value"] = pd.to_numeric(occ_ratings["Data Value"], errors="coerce")
    occ_ratings = occ_ratings.dropna(subset=["Task ID", "Data Value"])
    if occ_ratings.empty:
        return pd.DataFrame(columns=empty_cols)

    occ_ratings["Task ID"] = occ_ratings["Task ID"].astype(int)
    scale_id = occ_ratings["Scale ID"].astype(str).str.upper()

    # 1. Importance (IM)
    im_df = (
        occ_ratings[scale_id == "IM"]
        .groupby("Task ID", as_index=False)["Data Value"]
        .mean()
        .rename(columns={"Data Value": "Importance"})
    )

    # 2. Relevance (RT)
    rt_df = (
        occ_ratings[scale_id == "RT"]
        .groupby("Task ID", as_index=False)["Data Value"]
        .mean()
        .rename(columns={"Data Value": "Relevance"})
    )

    # 3. Frequency (FT): weighted average across categories 1-7
    ft_raw = occ_ratings[scale_id == "FT"].copy()
    ft_raw["Category"] = pd.to_numeric(ft_raw["Category"], errors="coerce")
    ft_raw = ft_raw.dropna(subset=["Category"])
    if not ft_raw.empty:
        ft_raw["weighted"] = ft_raw["Category"] * ft_raw["Data Value"] / 100.0
        ft_df = (
            ft_raw.groupby("Task ID", as_index=False)["weighted"]
            .sum()
            .rename(columns={"weighted": "Frequency"})
        )
    else:
        ft_df = pd.DataFrame(columns=["Task ID", "Frequency"])

    all_ids = pd.DataFrame({"Task ID": sorted(occ_ratings["Task ID"].unique())})
    merged = (
        all_ids.merge(im_df, on="Task ID", how="left")
        .merge(rt_df, on="Task ID", how="left")
        .merge(ft_df, on="Task ID", how="left")
    )

    # Preserve NaN for missing source ratings rather than fabricating values;
    # compute Task_Priority using available normalized scales (0.0 if completely unrated).
    im_norm = _min_max_norm(merged["Importance"]) if merged["Importance"].notna().any() else pd.Series(0.0, index=merged.index)
    rt_norm = _min_max_norm(merged["Relevance"]) if merged["Relevance"].notna().any() else pd.Series(0.0, index=merged.index)
    ft_norm = _min_max_norm(merged["Frequency"]) if merged["Frequency"].notna().any() else pd.Series(0.0, index=merged.index)

    merged["Task_Priority"] = (
        0.5 * im_norm.where(merged["Importance"].notna(), 0.0)
        + 0.3 * rt_norm.where(merged["Relevance"].notna(), 0.0)
        + 0.2 * ft_norm.where(merged["Frequency"].notna(), 0.0)
    ).round(4)

    return merged[empty_cols]


def get_onet_tasks_with_ratings(
    datasets: ONETDatasets,
    onet_code: str,
    max_tasks: int = 8,
) -> pd.DataFrame:
    """
    Fetch deduplicated O*NET tasks for an occupation joined with task_ratings.csv.

    Tasks are sorted by Task_Priority descending (then Importance descending)
    before taking top max_tasks, preventing duplicate task inflation.
    """
    empty_cols = [
        "Task ID",
        "Task",
        "Importance",
        "Relevance",
        "Frequency",
        "Task_Priority",
        "Ratings_Source",
    ]
    if datasets.task_statements.empty or not onet_code:
        return pd.DataFrame(columns=empty_cols)

    tasks = datasets.task_statements[
        datasets.task_statements["O*NET-SOC Code"].astype(str) == str(onet_code)
    ].copy()
    if tasks.empty:
        return pd.DataFrame(columns=empty_cols)

    tasks["Task"] = tasks["Task"].fillna("").astype(str).str.strip()
    tasks = tasks[tasks["Task"] != ""]
    tasks["Task ID"] = pd.to_numeric(tasks["Task ID"], errors="coerce")
    tasks = tasks.dropna(subset=["Task ID"])
    if tasks.empty:
        return pd.DataFrame(columns=empty_cols)
    tasks["Task ID"] = tasks["Task ID"].astype(int)

    # Deduplicate by Task ID and normalized Task text to avoid duplicate task inflation
    tasks = tasks.drop_duplicates(subset=["Task ID"]).drop_duplicates(subset=["Task"])

    ratings = extract_task_ratings_for_occupation(datasets.task_ratings, onet_code)
    if not ratings.empty:
        merged = tasks[["Task ID", "Task"]].merge(ratings, on="Task ID", how="left")
        merged["Ratings_Source"] = np.where(
            merged["Importance"].notna(),
            "O*NET task_ratings.csv",
            "Unrated (no O*NET Importance rating)",
        )
        merged["Task_Priority"] = merged["Task_Priority"].fillna(0.0)
    else:
        merged = tasks[["Task ID", "Task"]].copy()
        merged["Importance"] = np.nan
        merged["Relevance"] = np.nan
        merged["Frequency"] = np.nan
        merged["Task_Priority"] = 0.0
        merged["Ratings_Source"] = "Equal-weight fallback (no O*NET ratings)"

    merged = merged.sort_values(
        by=["Task_Priority", "Importance", "Task ID"],
        ascending=[False, False, True],
    ).reset_index(drop=True)

    if max_tasks > 0:
        merged = merged.head(max_tasks).reset_index(drop=True)

    return merged[empty_cols]
