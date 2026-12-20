"""Leakage-safe grouped-CV training, evaluation, OOD investigation, and reporting for occupation exposure models."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import joblib
import matplotlib
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_val_predict, train_test_split
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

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
    build_data_source_audit,
    get_or_compute_onet_embeddings,
    prepare_eloundou_dataset,
    prepare_felten_aioe_dataset,
)

SEED = 42


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray, clip_0_100: bool = False) -> dict[str, Any]:
    """Compute R2, MAE, and Spearman rho (plus clipped [0, 100] metrics when applicable)."""
    rho = float(spearmanr(y_true, y_pred)[0])
    out: dict[str, Any] = {
        "R2": round(float(r2_score(y_true, y_pred)), 4),
        "MAE": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "Spearman": round(rho if np.isfinite(rho) else 0.0, 4),
    }
    if clip_0_100:
        clipped = np.clip(y_pred, 0.0, 100.0)
        rho_c = float(spearmanr(y_true, clipped)[0])
        out["clipped_0_100"] = {
            "R2": round(float(r2_score(y_true, clipped)), 4),
            "MAE": round(float(mean_absolute_error(y_true, clipped)), 4),
            "Spearman": round(rho_c if np.isfinite(rho_c) else 0.0, 4),
        }
    return out


def build_candidate_models() -> dict[str, Any]:
    """CPU-compatible candidate regressors with scaling inside sklearn Pipelines."""
    return {
        "dummy_mean": DummyRegressor(strategy="mean"),
        "ridge": make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-1, 4, 25))),
        "random_forest": RandomForestRegressor(
            n_estimators=300, min_samples_leaf=3, n_jobs=-1, random_state=SEED
        ),
        "grad_boosting": GradientBoostingRegressor(
            n_estimators=300,
            max_depth=3,
            learning_rate=0.05,
            subsample=0.8,
            random_state=SEED,
        ),
        "mlp": make_pipeline(
            StandardScaler(),
            MLPRegressor(
                hidden_layer_sizes=(128, 64),
                alpha=1e-2,
                early_stopping=True,
                max_iter=500,
                random_state=SEED,
            ),
        ),
    }


def evaluate_ood_similarity(
    X_train: np.ndarray,
    y_train: np.ndarray,
    groups_train: np.ndarray,
    best_estimator: Any,
) -> dict[str, Any]:
    """
    Evaluate max cosine similarity to training-fold embeddings as an OOD abstention signal
    using training GroupKFold predictions only (never touching held-out test data).
    """
    gkf = GroupKFold(n_splits=5)
    sim_max = np.zeros(len(X_train), dtype=float)
    oof_preds = np.zeros(len(X_train), dtype=float)

    for tr_idx, va_idx in gkf.split(X_train, y_train, groups_train):
        est = clone(best_estimator)
        est.fit(X_train[tr_idx], y_train[tr_idx])
        oof_preds[va_idx] = est.predict(X_train[va_idx])
        # Embeddings are already L2-normalized
        sims = np.dot(X_train[va_idx], X_train[tr_idx].T)
        sim_max[va_idx] = sims.max(axis=1)

    abs_err = np.abs(y_train - oof_preds)
    rho, pval = spearmanr(sim_max, abs_err)
    q10, q25, q50 = np.quantile(sim_max, [0.10, 0.25, 0.50])

    bins = {
        f"lt_p10 (<{q10:.3f})": sim_max < q10,
        f"p10_to_p25 ({q10:.3f}-{q25:.3f})": (sim_max >= q10) & (sim_max < q25),
        f"p25_to_p50 ({q25:.3f}-{q50:.3f})": (sim_max >= q25) & (sim_max < q50),
        f"ge_p50 (>={q50:.3f})": sim_max >= q50,
    }
    bin_mae = {
        label: {
            "n": int(mask.sum()),
            "mae": round(float(abs_err[mask].mean()), 4) if mask.any() else None,
        }
        for label, mask in bins.items()
    }
    return {
        "sim_max_quantiles": {
            "p10": round(float(q10), 4),
            "p25": round(float(q25), 4),
            "p50": round(float(q50), 4),
            "min": round(float(sim_max.min()), 4),
            "max": round(float(sim_max.max()), 4),
        },
        "spearman_sim_vs_abs_error": {
            "rho": round(float(rho) if np.isfinite(rho) else 0.0, 4),
            "p_value": round(float(pval) if np.isfinite(pval) else 1.0, 4),
        },
        "mae_by_similarity_bin": bin_mae,
    }


def run_experiment(
    source_name: str,
    df: pd.DataFrame,
    mapping_report: dict[str, Any],
    code_to_emb: dict[str, np.ndarray],
    out_dir: Path,
    is_percentage: bool,
) -> dict[str, Any]:
    """Train, cross-validate by 6-digit SOC, evaluate on held-out grouped test, and save artifacts."""
    exp_dir = out_dir / source_name
    exp_dir.mkdir(parents=True, exist_ok=True)

    X = np.vstack([code_to_emb[c] for c in df["onet_code"].tolist()]).astype("float32")
    y = df["y"].to_numpy(dtype=float)
    groups = df["soc6"].to_numpy()

    # Primary evaluation: GroupShuffleSplit by 6-digit SOC family
    gss = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=SEED)
    tr_idx, te_idx = next(gss.split(X, y, groups))
    X_tr, X_te = X[tr_idx], X[te_idx]
    y_tr, y_te = y[tr_idx], y[te_idx]
    g_tr, g_te = groups[tr_idx], groups[te_idx]

    gkf = GroupKFold(n_splits=5)
    models = build_candidate_models()
    cv_results: dict[str, Any] = {}
    for name, est in models.items():
        oof = cross_val_predict(clone(est), X_tr, y_tr, cv=gkf, groups=g_tr)
        cv_results[name] = compute_metrics(y_tr, oof, clip_0_100=is_percentage)

    best_name = max(
        (n for n in cv_results if n != "dummy_mean"),
        key=lambda n: cv_results[n]["R2"],
    )
    best_model = clone(models[best_name]).fit(X_tr, y_tr)
    test_preds = best_model.predict(X_te)
    test_metrics = compute_metrics(y_te, test_preds, clip_0_100=is_percentage)
    dummy_test_preds = clone(models["dummy_mean"]).fit(X_tr, y_tr).predict(X_te)
    dummy_test_metrics = compute_metrics(y_te, dummy_test_preds, clip_0_100=is_percentage)

    # Secondary diagnostic: random 80/20 split (to measure sibling-SOC leakage)
    X_rtr, X_rte, y_rtr, y_rte = train_test_split(X, y, test_size=0.20, random_state=SEED)
    rand_model = clone(models[best_name]).fit(X_rtr, y_rtr)
    rand_test_metrics = compute_metrics(y_rte, rand_model.predict(X_rte), clip_0_100=is_percentage)

    # OOD cosine-similarity calibration on training split only
    ood_report = evaluate_ood_similarity(X_tr, y_tr, g_tr, models[best_name])

    # Save artifacts
    artifact = {
        "source_name": source_name,
        "best_model_name": best_name,
        "model": best_model,
        "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
        "is_percentage_0_100": is_percentage,
        "target_scale": mapping_report["target_scale"],
        "n_train": int(len(y_tr)),
        "n_test": int(len(y_te)),
    }
    joblib.dump(artifact, exp_dir / "model.joblib")

    metrics_payload = {
        "source_name": source_name,
        "target_column": mapping_report["target_column"],
        "target_scale": mapping_report["target_scale"],
        "is_percentage_0_100": is_percentage,
        "n_total": int(len(df)),
        "n_train": int(len(y_tr)),
        "n_test": int(len(y_te)),
        "n_train_soc6_groups": int(len(np.unique(g_tr))),
        "n_test_soc6_groups": int(len(np.unique(g_te))),
        "grouped_cv_5fold": cv_results,
        "best_model_selected_by_cv": best_name,
        "held_out_grouped_test": {
            "best_model": test_metrics,
            "dummy_mean_baseline": dummy_test_metrics,
        },
        "secondary_random_split_diagnostic": rand_test_metrics,
        "ood_similarity_analysis": ood_report,
    }
    (exp_dir / "metrics.json").write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
    (exp_dir / "mapping_report.json").write_text(json.dumps(mapping_report, indent=2), encoding="utf-8")

    # Predicted vs actual plot
    plot_preds = np.clip(test_preds, 0.0, 100.0) if is_percentage else test_preds
    plt.figure(figsize=(5.5, 5.5))
    plt.scatter(y_te, plot_preds, s=16, alpha=0.65, edgecolors="none")
    lo = float(min(y_te.min(), plot_preds.min()))
    hi = float(max(y_te.max(), plot_preds.max()))
    plt.plot([lo, hi], [lo, hi], "r--", linewidth=1.2)
    plt.xlabel(f"Actual ({mapping_report['target_column']})")
    plt.ylabel("Predicted")
    plt.title(
        f"{source_name} ({best_name})\n"
        f"Grouped Test R2={test_metrics['R2']:.3f}, MAE={test_metrics['MAE']:.2f}, rho={test_metrics['Spearman']:.3f}"
    )
    plt.tight_layout()
    plt.savefig(exp_dir / "pred_vs_actual.png", dpi=150)
    plt.close()

    return metrics_payload


def write_comparison_markdown(all_metrics: list[dict[str, Any]], out_path: Path) -> None:
    """Write a concise markdown model-comparison summary across all evaluated sources."""
    lines = [
        "# Occupation-Level Exposure Model Comparison Report",
        "",
        "| Source | Scale | n_train / n_test | Best CV Model | Grouped CV R2 / MAE / rho | Held-Out Grouped Test R2 / MAE / rho | Dummy Test R2 / MAE | Random-Split Diag R2 |",
        "| :--- | :--- | :---: | :--- | :--- | :--- | :--- | :---: |",
    ]
    for m in all_metrics:
        b = m["best_model_selected_by_cv"]
        cv = m["grouped_cv_5fold"][b]
        ht = m["held_out_grouped_test"]["best_model"]
        dm = m["held_out_grouped_test"]["dummy_mean_baseline"]
        rs = m["secondary_random_split_diagnostic"]
        lines.append(
            f"| `{m['source_name']}` | {m['target_scale']} | {m['n_train']} / {m['n_test']} | `{b}` | "
            f"{cv['R2']:.3f} / {cv['MAE']:.2f} / {cv['Spearman']:.3f} | "
            f"{ht['R2']:.3f} / {ht['MAE']:.2f} / {ht['Spearman']:.3f} | "
            f"{dm['R2']:.3f} / {dm['MAE']:.2f} | {rs['R2']:.3f} |"
        )
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--source",
        default="all",
        choices=["eloundou_human_beta", "eloundou_dv_beta", "felten_aioe", "all"],
    )
    ap.add_argument("--out", default=str(REPO_ROOT / "artifacts" / "ml_exposure"))
    args = ap.parse_args()

    settings = get_settings()
    datasets = load_onet_datasets(settings.data_dir)
    canon_df = build_canonical_onet_texts(datasets, max_tasks=10)
    emb_cache = settings.cache_dir / "ml_exposure" / "onet_minilm_embeddings.npz"
    model_id = f"sentence-transformers/{settings.embedding_model_name}"
    embs = get_or_compute_onet_embeddings(canon_df, emb_cache, model_name=model_id)
    code_to_emb = {c: embs[i] for i, c in enumerate(canon_df["onet_code"].tolist())}

    sources_dir = settings.data_dir / "ml_sources"
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    prepared: list[tuple[str, pd.DataFrame, dict[str, Any], bool]] = []
    el_csv = sources_dir / "eloundou_occ_level.csv"
    aioe_xlsx = sources_dir / "AIOE_DataAppendix.xlsx"

    if args.source in {"eloundou_human_beta", "all"}:
        df_hb, rep_hb = prepare_eloundou_dataset(el_csv, canon_df, "human_rating_beta")
        prepared.append(("eloundou_human_beta", df_hb, rep_hb, True))
    if args.source in {"eloundou_dv_beta", "all"}:
        df_db, rep_db = prepare_eloundou_dataset(el_csv, canon_df, "dv_rating_beta")
        prepared.append(("eloundou_dv_beta", df_db, rep_db, True))
    if args.source in {"felten_aioe", "all"} and aioe_xlsx.exists():
        df_ai, rep_ai = prepare_felten_aioe_dataset(aioe_xlsx, canon_df)
        prepared.append(("felten_aioe", df_ai, rep_ai, False))

    all_reports = [rep for _, _, rep, _ in prepared]
    audit = build_data_source_audit(all_reports)
    (out_dir / "data_source_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")

    all_metrics = []
    for name, df_src, rep_src, is_pct in prepared:
        m = run_experiment(name, df_src, rep_src, code_to_emb, out_dir, is_pct)
        all_metrics.append(m)
        ht = m["held_out_grouped_test"]["best_model"]
        print(
            f"[{name}] best={m['best_model_selected_by_cv']} | n_train={m['n_train']} n_test={m['n_test']} | "
            f"Test R2={ht['R2']:.3f} MAE={ht['MAE']:.2f} Spearman={ht['Spearman']:.3f}"
        )

    write_comparison_markdown(all_metrics, out_dir / "model_comparison_report.md")


if __name__ == "__main__":
    main()
