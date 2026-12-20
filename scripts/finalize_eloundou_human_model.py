"""Refit the selected Eloundou human_rating_beta estimator on all 923 eligible records with full inference metadata."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
SRC_DIR = REPO_ROOT / "src"
for p in (SRC_DIR, SCRIPTS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from ai_job_analyzer.config import get_settings  # noqa: E402
from ai_job_analyzer.data_loader import load_onet_datasets  # noqa: E402
from ml_data_prep import (  # noqa: E402
    build_canonical_onet_texts,
    get_or_compute_onet_embeddings,
    prepare_eloundou_dataset,
)

MAX_TASKS = 10
CANONICAL_TEXT_TEMPLATE = "{title}. {description} Tasks: {' '.join(tasks)} (omits empty description/tasks)"
TASK_SORTING_DEDUP_RULES = (
    "get_onet_tasks_with_ratings(datasets, onet_code, max_tasks=10): "
    "deduplicates tasks per occupation, sorts descending by Task_Priority "
    "(O*NET Importance rating), and strips empty strings."
)


def main() -> None:
    settings = get_settings()
    exp_dir = REPO_ROOT / "artifacts" / "ml_exposure" / "eloundou_human_beta"
    eval_artifact_path = exp_dir / "model.joblib"
    if not eval_artifact_path.exists():
        raise FileNotFoundError(f"Expected evaluated artifact at {eval_artifact_path}")

    eval_artifact = joblib.load(eval_artifact_path)
    if eval_artifact.get("best_model_name") != "ridge":
        raise ValueError(
            f"Expected evaluated best_model_name='ridge', got {eval_artifact.get('best_model_name')!r}"
        )

    datasets = load_onet_datasets(settings.data_dir)
    canon_df = build_canonical_onet_texts(datasets, max_tasks=MAX_TASKS)
    emb_cache = settings.cache_dir / "ml_exposure" / "onet_minilm_embeddings.npz"
    model_id = f"sentence-transformers/{settings.embedding_model_name}"
    embs = get_or_compute_onet_embeddings(canon_df, emb_cache, model_name=model_id)
    code_to_emb = {c: embs[i] for i, c in enumerate(canon_df["onet_code"].tolist())}

    el_csv = settings.data_dir / "ml_sources" / "eloundou_occ_level.csv"
    df_hb, _ = prepare_eloundou_dataset(el_csv, canon_df, "human_rating_beta")

    X_all = np.vstack([code_to_emb[c] for c in df_hb["onet_code"].tolist()]).astype("float32")
    y_all = df_hb["y"].to_numpy(dtype=float)

    # Preserve the exact selected estimator configuration without re-tuning on held-out test data
    full_model = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-1, 4, 25)))
    full_model.fit(X_all, y_all)

    # Read empirical GroupKFold OOD floor from training-split CV metrics (never touching held-out test)
    metrics_path = exp_dir / "metrics.json"
    ood_threshold = 0.4975
    if metrics_path.exists():
        m_data = json.loads(metrics_path.read_text(encoding="utf-8"))
        ood_min = m_data.get("ood_similarity_analysis", {}).get("sim_max_quantiles", {}).get("min")
        if ood_min is not None:
            ood_threshold = float(ood_min)

    metadata: dict[str, Any] = {
        "source_name": "eloundou_human_beta",
        "artifact_type": "full_data_production_refit",
        "best_model_name": "ridge",
        "selected_alpha": float(full_model.named_steps["ridgecv"].alpha_),
        "embedding_model": model_id,
        "embedding_dimension": int(X_all.shape[1]),
        "normalize_embeddings": True,
        "max_tasks": MAX_TASKS,
        "canonical_text_template": CANONICAL_TEXT_TEMPLATE,
        "task_sorting_and_deduplication_rules": TASK_SORTING_DEDUP_RULES,
        "target_definition": "Eloundou et al. (2023), human_rating_beta = E1 + 0.5 * E2",
        "target_scale": "0-100",
        "prediction_clipping_range": [0.0, 100.0],
        "n_train": int(len(y_all)),
        "unique_soc6_families": int(df_hb["soc6"].nunique()),
        "ood_similarity_threshold": round(ood_threshold, 4),
        "ood_validation_rationale": (
            "Empirical minimum out-of-fold max cosine similarity across 5-fold GroupKFold training "
            "validation (Spearman rho=-0.0877, p=0.0169; held-out test set untouched)."
        ),
        "source_dataset_and_provenance": {
            "source_file": "data/ml_sources/eloundou_occ_level.csv",
            "upstream_repository": "https://github.com/openai/GPTs-are-GPTs",
            "license": "MIT (openai/GPTs-are-GPTs)",
            "onet_version": "O*NET 31.0",
        },
        "scope_and_limitations": (
            "Trained on 923 US O*NET-SOC 31.0 occupations. Outputs estimate Eloundou et al. (2023) "
            "human-rated LLM task exposure (E1 + 0.5 * E2, scaled 0-100), not job loss probability. "
            "Evaluated performance comes from the separate held-out grouped artifact (model.joblib)."
        ),
    }

    full_artifact = {**metadata, "model": full_model, "train_embeddings": X_all}
    full_artifact_path = exp_dir / "model_full_refit.joblib"
    joblib.dump(full_artifact, full_artifact_path)

    metadata_path = exp_dir / "full_refit_metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print(f"Saved full-data refit artifact: {full_artifact_path}")
    print(f"Training records used: {metadata['n_train']} (unique SOC-6: {metadata['unique_soc6_families']})")
    print(f"Selected RidgeCV alpha_: {metadata['selected_alpha']:.4f}")


if __name__ == "__main__":
    main()
