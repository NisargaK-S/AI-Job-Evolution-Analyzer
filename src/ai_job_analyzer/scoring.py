"""Deterministic task-level and occupation-level AI exposure scoring."""

from __future__ import annotations

import math
from typing import Any
import numpy as np
import pandas as pd


SIGNAL_MIN = 1.0
SIGNAL_MAX = 5.0


def parse_signal(value: object) -> float:
    """
    Validate and clamp a finite numeric signal to [1.0, 5.0].

    Missing, None, boolean, non-numeric, NaN, or +/-inf inputs return np.nan
    so missing evidence is never silently converted into a neutral 3.0 rating.
    """
    try:
        if isinstance(value, bool) or value is None:
            return float("nan")
        num = float(value)  # type: ignore[arg-type]
        if not math.isfinite(num):
            return float("nan")
        return float(min(SIGNAL_MAX, max(SIGNAL_MIN, num)))
    except Exception:
        return float("nan")


def compute_task_exposure_score(
    tool_coverage: object,
    trend_momentum: object,
    judgment_reliance: object,
) -> float:
    """
    Compute normalized task-level AI exposure score in [0.0, 100.0].

    Formula:
        Exposure Score = 25 * [0.5*(T - 1) + 0.3*(M - 1) + 0.2*(5 - J)]
    where:
        T = tool_coverage (technical feasibility, 1-5)
        M = trend_momentum (model capability/momentum, 1-5)
        J = judgment_reliance (human judgment requirement, 1-5)

    Returns np.nan if any required input (T, M, J) is missing or non-finite.
    """
    t = parse_signal(tool_coverage)
    m = parse_signal(trend_momentum)
    j = parse_signal(judgment_reliance)

    if not (math.isfinite(t) and math.isfinite(m) and math.isfinite(j)):
        return float("nan")

    raw = 25.0 * (0.5 * (t - 1.0) + 0.3 * (m - 1.0) + 0.2 * (5.0 - j))
    bounded = float(min(100.0, max(0.0, raw)))
    return round(bounded, 2)


def classify_task(automation_potential: float, human_dependency: float) -> str:
    """
    Classify a task based on Automation Potential (T) and Human Dependency (J).

    Thresholds:
        - Highly Automatable: Automation_Potential >= 4 and Human_Dependency <= 2
        - Human-dependent:    Human_Dependency >= 4
        - AI-augmented:       All other valid combinations
        - Insufficient evidence: When T or J is missing/NaN
    """
    if not (math.isfinite(automation_potential) and math.isfinite(human_dependency)):
        return "Insufficient evidence"
    if automation_potential >= 4.0 and human_dependency <= 2.0:
        return "Highly Automatable"
    if human_dependency >= 4.0:
        return "Human-dependent"
    return "AI-augmented"


def calculate_exposure_scores(
    tasks_df: pd.DataFrame,
    signals_df: pd.DataFrame,
) -> tuple[pd.DataFrame, float | None]:
    """
    Join task data with signal scores and compute task-level and occupation-level scores.

    Missing-value policy:
        - Tasks missing T, M, or J receive Exposure_Score=NaN, Classification='Insufficient evidence',
          and are excluded from occupation-level aggregation.
        - When valid positive O*NET Importance weights exist on valid tasks, uses Importance-weighted mean;
          otherwise falls back to equal-weight mean across valid tasks.
        - If no tasks have valid exposure scores, returns overall_score=None.
    """
    if tasks_df.empty:
        return pd.DataFrame(), None

    df = tasks_df.merge(signals_df, on="Task ID", how="left")

    for col in ("tool_coverage", "trend_momentum", "judgment_reliance"):
        if col not in df.columns:
            df[col] = float("nan")
        df[col] = df[col].map(parse_signal)

    df["Automation_Potential"] = df["tool_coverage"].round(2)
    df["Human_Dependency"] = df["judgment_reliance"].round(2)

    df["Exposure_Score"] = [
        compute_task_exposure_score(t, m, j)
        for t, m, j in zip(
            df["tool_coverage"], df["trend_momentum"], df["judgment_reliance"]
        )
    ]

    df["Classification"] = [
        classify_task(a, h)
        for a, h in zip(df["Automation_Potential"], df["Human_Dependency"])
    ]

    if "Signal_Status" not in df.columns:
        rationale_series = (
            df["rationale"].astype(str)
            if "rationale" in df.columns
            else pd.Series([""] * len(df), index=df.index)
        )
        df["Signal_Status"] = np.where(
            rationale_series.str.contains("fallback", case=False, na=False),
            "Fallback",
            "LLM",
        )

    valid_score_mask = df["Exposure_Score"].notna() & np.isfinite(df["Exposure_Score"])
    df["Included_In_Aggregate"] = valid_score_mask
    df["Score_Status"] = np.where(
        ~valid_score_mask,
        "Insufficient evidence",
        np.where(df["Signal_Status"] == "Fallback", "Heuristic fallback", "LLM-scored"),
    )

    df = df.sort_values(
        by=["Exposure_Score", "Task ID"],
        ascending=[False, True],
        na_position="last",
    ).reset_index(drop=True)
    df["Exposure_Rank"] = np.where(
        df["Exposure_Score"].notna(), df.index + 1, np.nan
    )

    valid_df = df[df["Exposure_Score"].notna()]
    if valid_df.empty:
        return df, None

    if "Importance" in valid_df.columns:
        weights = pd.to_numeric(valid_df["Importance"], errors="coerce").replace(
            [np.inf, -np.inf], np.nan
        )
        w_mask = weights.notna() & (weights > 0)
        if w_mask.any():
            overall = float(
                (valid_df.loc[w_mask, "Exposure_Score"] * weights[w_mask]).sum()
                / weights[w_mask].sum()
            )
        else:
            overall = float(valid_df["Exposure_Score"].mean())
    else:
        overall = float(valid_df["Exposure_Score"].mean())

    if not math.isfinite(overall):
        return df, None

    return df, round(min(100.0, max(0.0, overall)), 2)


def compute_score_breakdown(analysis_df: pd.DataFrame) -> dict[str, Any]:
    """
    Compute separate official-only vs blended aggregate scores and weighting basis
    without fabricating an official score when no valid official tasks exist.
    """
    if analysis_df.empty or "Exposure_Score" not in analysis_df.columns:
        return {
            "official_only_score": None,
            "blended_score": None,
            "score_composition": "unavailable",
            "weighting_basis": "Unavailable",
        }

    valid_df = analysis_df[analysis_df["Exposure_Score"].notna()].copy()
    if valid_df.empty:
        return {
            "official_only_score": None,
            "blended_score": None,
            "score_composition": "unavailable",
            "weighting_basis": "Unavailable",
        }

    def _agg(sub_df: pd.DataFrame) -> tuple[float | None, str]:
        if sub_df.empty:
            return None, "Unavailable"
        if "Importance" in sub_df.columns:
            weights = pd.to_numeric(sub_df["Importance"], errors="coerce").replace(
                [np.inf, -np.inf], np.nan
            )
            w_mask = weights.notna() & (weights > 0)
            if w_mask.any():
                val = float(
                    (sub_df.loc[w_mask, "Exposure_Score"] * weights[w_mask]).sum()
                    / weights[w_mask].sum()
                )
                if math.isfinite(val):
                    has_official_ratings = (
                        sub_df["Ratings_Source"].astype(str).eq("O*NET task_ratings.csv").all()
                        if "Ratings_Source" in sub_df.columns
                        else True
                    )
                    basis_str = "O*NET Importance-weighted" if has_official_ratings else "Mixed O*NET + equal-weight"
                    return round(min(100.0, max(0.0, val)), 2), basis_str
        val = float(sub_df["Exposure_Score"].mean())
        if not math.isfinite(val):
            return None, "Unavailable"
        return round(min(100.0, max(0.0, val)), 2), "Equal-weight fallback"

    prov_series = (
        valid_df["Task_Provenance"].astype(str)
        if "Task_Provenance" in valid_df.columns
        else pd.Series(["O*NET Official Task"] * len(valid_df), index=valid_df.index)
    )
    official_mask = prov_series == "O*NET Official Task"
    official_df = valid_df[official_mask]
    supp_df = valid_df[~official_mask]

    official_score, official_weight_basis = _agg(official_df)
    blended_score, blended_weight_basis = _agg(valid_df)

    if not official_df.empty and supp_df.empty:
        composition = "official_only"
        basis = official_weight_basis
    elif official_df.empty and not supp_df.empty:
        if (
            "Task_Provenance" in supp_df.columns
            and supp_df["Task_Provenance"].astype(str).eq("User-Supplied Task").all()
        ):
            composition = "user_supplied_only"
            basis = "Equal-weight (user-supplied tasks)"
        else:
            composition = "supplementary_only"
            basis = "Equal-weight (supplementary/template tasks)"
    elif not official_df.empty and not supp_df.empty:
        composition = "blended"
        basis = f"Blended ({blended_weight_basis})"
    else:
        composition = "unavailable"
        basis = "Unavailable"

    return {
        "official_only_score": official_score,
        "blended_score": blended_score,
        "score_composition": composition,
        "weighting_basis": basis,
    }
