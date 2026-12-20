"""Data preparation, canonical O*NET text construction, frozen MiniLM caching, and label-source auditing."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_job_analyzer.config import get_settings  # noqa: E402
from ai_job_analyzer.data_loader import (  # noqa: E402
    ONETDatasets,
    get_onet_tasks_with_ratings,
    load_onet_datasets,
)
from ai_job_analyzer.pipeline import _load_embedder  # noqa: E402


def normalize_soc_6(code: object) -> str:
    """Extract the 6-digit SOC family prefix (e.g., '15-2051' from '15-2051.01')."""
    s = str(code or "").strip()
    return s.split(".")[0] if "." in s else s


def build_canonical_onet_texts(
    datasets: ONETDatasets,
    max_tasks: int = 10,
) -> pd.DataFrame:
    """
    Build deterministic canonical occupation text for all O*NET-SOC codes using
    Title, Description, and deduplicated Task_Priority-sorted tasks.
    """
    occ = datasets.occupation_data[["O*NET-SOC Code", "Title", "Description"]].copy()
    occ["O*NET-SOC Code"] = occ["O*NET-SOC Code"].astype(str).str.strip()
    occ = occ.drop_duplicates(subset=["O*NET-SOC Code"]).reset_index(drop=True)

    rows: list[dict[str, Any]] = []
    for _, row in occ.iterrows():
        code = str(row["O*NET-SOC Code"]).strip()
        title = str(row["Title"] or "").strip()
        desc = str(row["Description"] or "").strip()
        tasks_df = get_onet_tasks_with_ratings(datasets, code, max_tasks=max_tasks)
        task_list = (
            [str(t).strip() for t in tasks_df["Task"].tolist() if str(t).strip()]
            if not tasks_df.empty
            else []
        )
        text = f"{title}. {desc}" if desc else title
        if task_list:
            text += f" Tasks: {' '.join(task_list)}"
        rows.append(
            {
                "onet_code": code,
                "soc6": normalize_soc_6(code),
                "title": title,
                "description": desc,
                "n_tasks_used": len(task_list),
                "text": text.strip(),
            }
        )
    return pd.DataFrame(rows)


def get_or_compute_onet_embeddings(
    canon_df: pd.DataFrame,
    cache_path: Path,
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
) -> np.ndarray:
    """Load or compute frozen normalized MiniLM embeddings for canonical O*NET texts."""
    text_digest = hashlib.sha256(
        "\n".join(f"{c}|{t}" for c, t in zip(canon_df["onet_code"], canon_df["text"])).encode("utf-8")
    ).hexdigest()

    if cache_path.exists():
        try:
            loaded = np.load(cache_path, allow_pickle=False)
            if (
                str(loaded["text_digest"].item()) == text_digest
                and str(loaded["model_name"].item()) == model_name
                and loaded["embeddings"].shape[0] == len(canon_df)
            ):
                return loaded["embeddings"].astype("float32")
        except Exception:
            pass

    embedder = _load_embedder(model_name)
    if embedder is None:
        raise RuntimeError(f"Could not load embedding model '{model_name}'.")

    embs = embedder.encode(
        canon_df["text"].tolist(),
        batch_size=64,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    ).astype("float32")

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        cache_path,
        embeddings=embs,
        text_digest=np.array(text_digest),
        model_name=np.array(model_name),
    )
    return embs


def prepare_eloundou_dataset(
    csv_path: Path,
    canon_df: pd.DataFrame,
    target_col: str,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Verify and join Eloundou et al. (2023) occ_level.csv onto canonical O*NET 31.0 texts."""
    raw = pd.read_csv(csv_path)
    total_source = len(raw)
    raw["onet_code"] = raw["O*NET-SOC Code"].astype(str).str.strip()
    dup_count = int(raw["onet_code"].duplicated().sum())
    dedup = raw.drop_duplicates(subset=["onet_code"]).copy()

    vals = pd.to_numeric(dedup[target_col], errors="coerce")
    valid_range = bool((vals.dropna() >= 0.0).all() and (vals.dropna() <= 1.0).all())
    if not valid_range:
        raise ValueError(f"Expected {target_col} fractions in [0, 1], got [{vals.min()}, {vals.max()}].")

    dedup["y"] = vals * 100.0
    dedup = dedup.dropna(subset=["y"])

    merged = dedup[["onet_code", "Title", "y"]].merge(
        canon_df, on="onet_code", how="inner"
    )
    unmatched_codes = sorted(set(dedup["onet_code"]) - set(canon_df["onet_code"]))

    report = {
        "source_name": f"eloundou_{target_col}",
        "source_file": str(csv_path.name),
        "target_column": target_col,
        "target_scale": "0-100 percentage (fraction * 100)",
        "license": "MIT (openai/GPTs-are-GPTs)",
        "total_source_records": total_source,
        "duplicate_source_codes": dup_count,
        "matched_onet_records": len(merged),
        "unmatched_source_records": len(unmatched_codes),
        "unmatched_sample": unmatched_codes[:10],
        "unique_soc6_families": int(merged["soc6"].nunique()),
        "y_min": round(float(merged["y"].min()), 4),
        "y_max": round(float(merged["y"].max()), 4),
        "y_mean": round(float(merged["y"].mean()), 4),
    }
    return merged.reset_index(drop=True), report


def prepare_felten_aioe_dataset(
    xlsx_path: Path,
    canon_df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Verify and map Felten, Raj, and Seamans AIOE ('Appendix A', 6-digit SOC)
    onto canonical O*NET 31.0 texts. Preserves raw AIOE standardized index (not 0-100%).
    """
    raw = pd.read_excel(xlsx_path, sheet_name="Appendix A")
    total_source = len(raw)
    raw["soc6"] = raw["SOC Code"].astype(str).str.strip()
    dup_count = int(raw["soc6"].duplicated().sum())
    dedup = raw.drop_duplicates(subset=["soc6"]).copy()
    dedup["y"] = pd.to_numeric(dedup["AIOE"], errors="coerce")
    dedup = dedup.dropna(subset=["y"])

    merged = canon_df.merge(dedup[["soc6", "Occupation Title", "y"]], on="soc6", how="inner")
    soc6_counts = merged.groupby("soc6")["onet_code"].count()
    one_to_one = int((soc6_counts == 1).sum())
    one_to_many = int((soc6_counts > 1).sum())
    unmatched_soc6 = sorted(set(dedup["soc6"]) - set(canon_df["soc6"]))

    report = {
        "source_name": "felten_aioe",
        "source_file": str(xlsx_path.name),
        "sheet_name": "Appendix A",
        "target_column": "AIOE",
        "target_scale": "Standardized index (mean ~0, NOT a 0-100 percentage)",
        "mapping_method": "6-digit SOC join (soc6 == O*NET-SOC prefix)",
        "total_source_records": total_source,
        "duplicate_source_soc6": dup_count,
        "matched_soc6_exact_1_to_1": one_to_one,
        "matched_soc6_1_to_many_onet_variants": one_to_many,
        "final_usable_onet_records": len(merged),
        "unmatched_source_soc6": len(unmatched_soc6),
        "unmatched_sample": unmatched_soc6[:15],
        "unique_soc6_families": int(merged["soc6"].nunique()),
        "y_min": round(float(merged["y"].min()), 4),
        "y_max": round(float(merged["y"].max()), 4),
        "y_mean": round(float(merged["y"].mean()), 4),
    }
    return merged.reset_index(drop=True), report


def build_data_source_audit(reports: list[dict[str, Any]]) -> dict[str, Any]:
    """Compile verified coverage and provenance audit across all investigated sources."""
    return {
        "verified_sources": reports,
        "unverified_or_excluded_sources": [
            {
                "source_name": "Frey & Osborne (2017)",
                "reason_excluded": (
                    "Computerisation probability (2010 SOC, 702 occupations) measures pre-LLM automation "
                    "risk rather than LLM task exposure, and has no official author-hosted raw CSV "
                    "(original data is a PDF/journal appendix requiring 2010->2018->O*NET-SOC crosswalk)."
                ),
            },
            {
                "source_name": "Michael Webb (2020)",
                "reason_excluded": (
                    "Patent-task overlap exposure uses Census/1990dd codes and Stata replication files "
                    "without a direct, permissively packaged official O*NET 31.0 CSV."
                ),
            },
        ],
    }


if __name__ == "__main__":
    settings = get_settings()
    ds = load_onet_datasets(settings.data_dir)
    canon = build_canonical_onet_texts(ds, max_tasks=10)
    print(f"Canonical O*NET texts built: {len(canon)} occupations")
    cache_file = settings.cache_dir / "ml_exposure" / "onet_minilm_embeddings.npz"
    embs = get_or_compute_onet_embeddings(canon, cache_file, model_name=f"sentence-transformers/{settings.embedding_model_name}")
    print(f"Frozen embeddings ready: shape={embs.shape}, dtype={embs.dtype}")
