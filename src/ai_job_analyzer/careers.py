"""Embedding-based adjacent O*NET career recommendations with cached occupation embeddings."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .data_loader import ONETDatasets, normalize_text


def _build_occupation_profiles(datasets: ONETDatasets) -> pd.DataFrame:
    """Build text profiles for all O*NET occupations using description and software skills."""
    if datasets.occupation_data.empty:
        return pd.DataFrame(columns=["O*NET-SOC Code", "Title", "Profile"])

    occ = datasets.occupation_data[["O*NET-SOC Code", "Title", "Description"]].copy()

    sw_map: dict[str, str] = {}
    if not datasets.software_skills.empty:
        grouped = (
            datasets.software_skills.groupby("O*NET-SOC Code")["Workplace Example"]
            .apply(
                lambda s: ", ".join(
                    list(dict.fromkeys(str(x).strip() for x in s if str(x).strip()))[:10]
                )
            )
        )
        sw_map = grouped.to_dict()

    profiles = []
    for _, row in occ.iterrows():
        code = str(row["O*NET-SOC Code"])
        title = str(row["Title"])
        desc = str(row["Description"])
        sw = sw_map.get(code, "")
        profile = f"{title}. {desc}"
        if sw:
            profile += f" Tools: {sw}."
        profiles.append(profile)

    occ["Profile"] = profiles
    return occ[["O*NET-SOC Code", "Title", "Profile"]].reset_index(drop=True)


def _get_cached_profiles_and_embeddings(
    datasets: ONETDatasets,
    embedder: Any | None,
    cache_dir: Path | None = None,
) -> tuple[pd.DataFrame, np.ndarray | None]:
    """Load or compute occupation profile embeddings once per datasets+embedder."""
    cache_map: dict[int, tuple[pd.DataFrame, np.ndarray | None]] = getattr(
        datasets, "_career_embedding_cache", {}
    )
    emb_key = id(embedder)
    if emb_key in cache_map:
        return cache_map[emb_key]

    profiles_df = _build_occupation_profiles(datasets)
    if profiles_df.empty or embedder is None:
        cache_map[emb_key] = (profiles_df, None)
        setattr(datasets, "_career_embedding_cache", cache_map)
        return profiles_df, None

    npz_path = (cache_dir / "career_embeddings.npz") if cache_dir is not None else None
    if npz_path is not None and npz_path.exists():
        try:
            loaded = np.load(npz_path, allow_pickle=False)
            embs = loaded["embeddings"]
            if embs.shape[0] == len(profiles_df):
                cache_map[emb_key] = (profiles_df, embs)
                setattr(datasets, "_career_embedding_cache", cache_map)
                return profiles_df, embs
        except Exception:
            pass

    try:
        embs = embedder.encode(
            profiles_df["Profile"].tolist(),
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).astype("float32")
        if npz_path is not None:
            npz_path.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(npz_path, embeddings=embs)
    except Exception:
        embs = None

    cache_map[emb_key] = (profiles_df, embs)
    setattr(datasets, "_career_embedding_cache", cache_map)
    return profiles_df, embs


def recommend_adjacent_careers(
    role: str,
    datasets: ONETDatasets,
    onet_code: str | None = None,
    skills_df: pd.DataFrame | None = None,
    embedder: Any | None = None,
    top_k: int = 5,
    cache_dir: Path | None = None,
) -> pd.DataFrame:
    """
    Recommend related O*NET occupations using cached profile embeddings (or token-overlap fallback).
    Excludes the source occupation code and never lets the LLM invent O*NET codes or titles.
    """
    columns = ["Source_Code", "Target_Code", "Career", "Similarity", "Reason"]
    profiles_df, all_embs = _get_cached_profiles_and_embeddings(
        datasets=datasets, embedder=embedder, cache_dir=cache_dir
    )
    if profiles_df.empty:
        return pd.DataFrame(columns=columns)

    # Build query profile
    query_parts = [role]
    if onet_code:
        match_row = profiles_df[profiles_df["O*NET-SOC Code"] == str(onet_code)]
        if not match_row.empty:
            query_parts = [str(match_row.iloc[0]["Profile"])]

    if skills_df is not None and not skills_df.empty and "Skill" in skills_df.columns:
        skill_list = ", ".join(str(s) for s in skills_df["Skill"].tolist()[:8])
        query_parts.append(f"Key skills: {skill_list}")

    query_text = " ".join(query_parts)

    keep_mask = profiles_df["O*NET-SOC Code"] != str(onet_code)
    candidates_df = profiles_df[keep_mask].reset_index(drop=True)
    if candidates_df.empty:
        return pd.DataFrame(columns=columns)

    sims: np.ndarray | None = None
    method = "O*NET profile embedding similarity"

    if embedder is not None and all_embs is not None:
        try:
            q_emb = embedder.encode(
                [query_text],
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            ).astype("float32")[0]
            cand_embs = all_embs[keep_mask.to_numpy()]
            sims = np.dot(cand_embs, q_emb)
        except Exception:
            sims = None

    if sims is None:
        method = "O*NET profile token-overlap similarity"
        q_tokens = set(normalize_text(query_text).split())
        scores = []
        for prof in candidates_df["Profile"].tolist():
            p_tokens = set(normalize_text(prof).split())
            union = q_tokens | p_tokens
            scores.append(len(q_tokens & p_tokens) / len(union) if union else 0.0)
        sims = np.asarray(scores, dtype=float)

    candidates_df = candidates_df.copy()
    candidates_df["Similarity"] = np.round(np.clip(sims, 0.0, 1.0), 3)
    candidates_df = (
        candidates_df.sort_values("Similarity", ascending=False)
        .drop_duplicates(subset=["O*NET-SOC Code"])
        .head(top_k)
        .reset_index(drop=True)
    )

    rows = [
        {
            "Source_Code": onet_code or "Custom",
            "Target_Code": str(row["O*NET-SOC Code"]),
            "Career": str(row["Title"]),
            "Similarity": float(row["Similarity"]),
            "Reason": (
                f"{method} ({float(row['Similarity']):.3f}) with "
                f"O*NET {row['O*NET-SOC Code']}."
            ),
        }
        for _, row in candidates_df.iterrows()
    ]

    return pd.DataFrame(rows, columns=columns)
