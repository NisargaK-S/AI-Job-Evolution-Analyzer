"""Standalone inference validation for the finalized full-data Eloundou human_rating_beta artifact."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
SRC_DIR = REPO_ROOT / "src"
for p in (SRC_DIR, SCRIPTS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from ai_job_analyzer.config import get_settings  # noqa: E402
from ai_job_analyzer.data_loader import get_onet_tasks_with_ratings, load_onet_datasets  # noqa: E402
from ai_job_analyzer.pipeline import _load_embedder  # noqa: E402


REQUIRED_METADATA_KEYS = {
    "embedding_model",
    "embedding_dimension",
    "normalize_embeddings",
    "max_tasks",
    "canonical_text_template",
    "task_sorting_and_deduplication_rules",
    "target_definition",
    "target_scale",
    "prediction_clipping_range",
    "n_train",
    "source_dataset_and_provenance",
}


def build_canonical_text_from_parts(title: str, description: str, tasks: list[str]) -> str:
    """Replicate canonical occupation text construction safely."""
    clean_title = (title or "").strip()
    clean_desc = (description or "").strip()
    clean_tasks = [str(t).strip() for t in tasks if str(t).strip()]
    if not clean_title and not clean_desc and not clean_tasks:
        raise ValueError("Cannot build occupation text from empty title, description, and tasks.")
    text = f"{clean_title}. {clean_desc}" if (clean_title and clean_desc) else (clean_title or clean_desc)
    if clean_tasks:
        text += f" Tasks: {' '.join(clean_tasks)}"
    return text.strip()


def predict_from_text(artifact: dict[str, Any], embedder: Any, text: str) -> float:
    """Embed text using artifact config, predict, and clip to recorded range."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Input text must be a non-empty string.")
    emb = embedder.encode(
        [text.strip()],
        convert_to_numpy=True,
        normalize_embeddings=bool(artifact["normalize_embeddings"]),
        show_progress_bar=False,
    ).astype("float32")
    if emb.shape != (1, int(artifact["embedding_dimension"])):
        raise ValueError(f"Expected embedding shape (1, {artifact['embedding_dimension']}), got {emb.shape}")
    raw_pred = float(artifact["model"].predict(emb)[0])
    lo, hi = artifact["prediction_clipping_range"]
    return float(np.clip(raw_pred, float(lo), float(hi)))


def main() -> None:
    artifact_path = (
        REPO_ROOT / "artifacts" / "ml_exposure" / "eloundou_human_beta" / "model_full_refit.joblib"
    )
    artifact = joblib.load(artifact_path)

    missing_keys = REQUIRED_METADATA_KEYS - set(artifact.keys())
    assert not missing_keys, f"Missing required metadata keys: {missing_keys}"
    assert artifact["n_train"] == 923, f"Expected n_train=923, got {artifact['n_train']}"
    assert artifact["prediction_clipping_range"] == [0.0, 100.0]

    settings = get_settings()
    datasets = load_onet_datasets(settings.data_dir)
    embedder = _load_embedder(artifact["embedding_model"])
    assert embedder is not None, "Failed to load recorded embedding model"

    # 1. Known O*NET occupation (15-2051.00 Data Scientists)
    occ_code = "15-2051.00"
    occ_row = datasets.occupation_data[datasets.occupation_data["O*NET-SOC Code"] == occ_code].iloc[0]
    tasks_df = get_onet_tasks_with_ratings(datasets, occ_code, max_tasks=int(artifact["max_tasks"]))
    tasks = tasks_df["Task"].tolist() if not tasks_df.empty else []
    known_text = build_canonical_text_from_parts(
        str(occ_row["Title"]), str(occ_row["Description"]), tasks
    )
    pred_known = predict_from_text(artifact, embedder, known_text)
    assert np.isfinite(pred_known) and 0.0 <= pred_known <= 100.0, f"Invalid prediction: {pred_known}"

    # 2. Missing description / tasks fallback (title-only)
    title_only_text = build_canonical_text_from_parts("Data Scientists", "", [])
    pred_title_only = predict_from_text(artifact, embedder, title_only_text)
    assert np.isfinite(pred_title_only) and 0.0 <= pred_title_only <= 100.0

    # 3. Empty / whitespace input handled safely via explicit ValueError
    for bad_input in ("", "   ", None):
        try:
            predict_from_text(artifact, embedder, bad_input)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected ValueError for empty input {bad_input!r}")

    try:
        build_canonical_text_from_parts("", "", [])
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for completely empty occupation fields")

    print("PASS: Standalone inference validation succeeded.")
    print(f"  Artifact: {artifact_path}")
    print(f"  Known occupation ({occ_code} - {occ_row['Title']}): predicted={pred_known:.2f} (finite, within [0, 100])")
    print(f"  Title-only missing-fields fallback: predicted={pred_title_only:.2f} (finite, within [0, 100])")
    print("  Empty/missing inputs: safely rejected with ValueError.")


if __name__ == "__main__":
    main()
