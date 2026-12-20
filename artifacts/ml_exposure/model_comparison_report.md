# Occupation-Level Exposure Model Comparison Report

| Source | Scale | n_train / n_test | Best CV Model | Grouped CV R2 / MAE / rho | Held-Out Grouped Test R2 / MAE / rho | Dummy Test R2 / MAE | Random-Split Diag R2 |
| :--- | :--- | :---: | :--- | :--- | :--- | :--- | :---: |
| `eloundou_human_beta` | 0-100 percentage (fraction * 100) | 741 / 182 | `ridge` | 0.743 / 8.09 / 0.875 | 0.783 / 7.72 / 0.890 | -0.000 / 18.20 | 0.730 |
| `eloundou_dv_beta` | 0-100 percentage (fraction * 100) | 741 / 182 | `mlp` | 0.761 / 7.89 / 0.888 | 0.807 / 8.08 / 0.903 | -0.006 / 20.46 | 0.780 |
| `felten_aioe` | Standardized index (mean ~0, NOT a 0-100 percentage) | 640 / 163 | `ridge` | 0.785 / 0.34 / 0.892 | 0.801 / 0.35 / 0.906 | -0.008 / 0.93 | 0.806 |

---

## Finalized Production Refit (`eloundou_human_beta`)

### Held-Out Evaluation vs. Full-Data Production Refit
- **Evaluated model (`artifacts/ml_exposure/eloundou_human_beta/model.joblib`):** Fit on `741` training occupations (`638` 6-digit SOC families) and evaluated on `182` held-out occupations (`160` 6-digit SOC families) with zero SOC-6 overlap (`R² = 0.7832`, `MAE = 7.7178`, `Spearman = 0.8900`; clipped `[0, 100]`: `R² = 0.7848`, `MAE = 7.6819`). Preserved unchanged along with `metrics.json`.
- **Full-data production refit (`artifacts/ml_exposure/eloundou_human_beta/model_full_refit.joblib`):** Refits the exact selected estimator (`Pipeline(StandardScaler, RidgeCV)` with `alphas=logspace(-1, 4, 25)`, selected `alpha_ = 562.3413`) on all `923` eligible Eloundou human-rated records (`798` 6-digit SOC families), without re-tuning on held-out test data. Metadata is also mirrored in `artifacts/ml_exposure/eloundou_human_beta/full_refit_metadata.json`.

### Recorded Inference Configuration
- **Artifact path:** `artifacts/ml_exposure/eloundou_human_beta/model_full_refit.joblib`
- **Embedding model:** `sentence-transformers/all-MiniLM-L6-v2` (dimension `384`, `normalize_embeddings = True`)
- **Maximum task count:** `10`
- **Canonical text template:** `"{title}. {description} Tasks: {' '.join(tasks)}"` (omits empty description or tasks)
- **Task sorting & deduplication:** `get_onet_tasks_with_ratings(datasets, onet_code, max_tasks=10)` deduplicates tasks per occupation, sorts descending by `Task_Priority` (O*NET Importance rating), and strips empty strings
- **Target definition & scale:** Eloundou et al. (2023) `human_rating_beta = E1 + 0.5 * E2`, scaled to `0–100`
- **Prediction clipping range:** `[0.0, 100.0]`
- **Training record count & provenance:** `923` occupations (`798` unique 6-digit SOC families) from `data/ml_sources/eloundou_occ_level.csv` (`openai/GPTs-are-GPTs`, MIT license) joined to O*NET 31.0

### Standalone Validation Results (`scripts/validate_eloundou_human_model.py`)
- Verified all required inference metadata keys, `n_train == 923`, and `[0.0, 100.0]` clipping range.
- Known occupation check (`15-2051.00 - Data Scientists`): predicted `64.36` (finite, within `[0, 100]`).
- Missing description/tasks fallback (`title`-only): predicted `51.01` (finite, within `[0, 100]`).
- Empty/whitespace/`None` inputs: safely rejected with `ValueError`.

### Scope & Limitations
- **US O*NET scope:** Trained exclusively on `923` US O*NET-SOC 31.0 occupations; non-US or emerging occupations outside O*NET 31.0 may have higher uncertainty.
- **Interpretation:** Outputs estimate Eloundou et al. (2023) human-rated LLM task exposure (`E1 + 0.5 * E2`, `0–100`), **not** job-loss probability or employment displacement forecasts.
- **Low-similarity diagnostic:** Training-fold OOD analysis showed weak negative correlation between nearest-neighbor cosine similarity and absolute error (`rho = -0.0877`), so low similarity (`< 0.62`) should be treated as a soft confidence notice rather than a hard rejection rule.

