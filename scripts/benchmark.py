"""Felten et al. AIOE Spearman correlation benchmark script.

This script never fabricates benchmark metrics. If no external benchmark CSV is
present, it reports status='pending_dataset' and exits cleanly.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_job_analyzer.config import get_settings  # noqa: E402
from ai_job_analyzer.pipeline import JobEvolutionPipeline  # noqa: E402


def normalize_soc_6(code: object) -> str:
    """Normalize O*NET-SOC (e.g., 15-2051.00) or 6-digit SOC (15-2051) to 6-digit SOC."""
    s = str(code or "").strip()
    return s.split(".")[0] if "." in s else s


def run_benchmark(
    benchmark_csv: Path,
    output_json: Path,
    sample_size: int = 30,
) -> dict:
    """Compute Spearman correlation between pipeline Exposure_Score and Felten AIOE."""
    if not benchmark_csv.exists():
        result = {
            "status": "pending_dataset",
            "reason": (
                f"Benchmark file not found at {benchmark_csv}. "
                "Place Felten et al. AIOE CSV with columns [soc_code, aioe_score] "
                "to run Spearman evaluation."
            ),
            "rho": None,
            "p_value": None,
            "n_matched": 0,
        }
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result

    bench_df = pd.read_csv(benchmark_csv)
    soc_col = next(
        (c for c in ["soc_code", "SOC Code", "O*NET-SOC Code", "soc"] if c in bench_df.columns),
        None,
    )
    score_col = next(
        (c for c in ["aioe_score", "AIOE", "exposure", "score"] if c in bench_df.columns),
        None,
    )
    if not soc_col or not score_col:
        raise ValueError(
            f"Benchmark CSV must include SOC code and AIOE score columns. Found: {list(bench_df.columns)}"
        )

    bench_df["soc6"] = bench_df[soc_col].map(normalize_soc_6)
    bench_df["aioe"] = pd.to_numeric(bench_df[score_col], errors="coerce")
    bench_df = bench_df.dropna(subset=["soc6", "aioe"]).groupby("soc6", as_index=False)["aioe"].mean()

    settings = get_settings()
    pipeline = JobEvolutionPipeline(settings=settings, init_rag=False)
    occ_df = pipeline.datasets.occupation_data.copy()
    occ_df["soc6"] = occ_df["O*NET-SOC Code"].map(normalize_soc_6)

    joined = occ_df.merge(bench_df, on="soc6", how="inner").drop_duplicates(subset=["soc6"])
    coverage_pct = round(100.0 * len(joined) / max(1, len(occ_df)), 2)

    if sample_size > 0 and len(joined) > sample_size:
        joined = joined.sample(n=sample_size, random_state=42)

    our_scores = []
    aioe_scores = []
    for _, row in joined.iterrows():
        res = pipeline.analyze(
            job_role=str(row["Title"]),
            confirmed_onet_code=str(row["O*NET-SOC Code"]),
            confirmed_onet_title=str(row["Title"]),
        )
        our_scores.append(res.overall_score)
        aioe_scores.append(float(row["aioe"]))

    if len(our_scores) < 3:
        result = {
            "status": "insufficient_matches",
            "n_matched": len(our_scores),
            "coverage_pct": coverage_pct,
            "rho": None,
            "p_value": None,
        }
    else:
        rho, p_val = spearmanr(our_scores, aioe_scores)
        result = {
            "status": "completed",
            "n_matched": len(our_scores),
            "coverage_pct": coverage_pct,
            "rho": round(float(rho), 4),
            "p_value": float(p_val),
        }

    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Benchmark exposure scores against Felten AIOE.")
    parser.add_argument(
        "--benchmark-csv",
        type=Path,
        default=REPO_ROOT / "data" / "benchmarks" / "felten_aioe.csv",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=REPO_ROOT / ".cache" / "benchmark_results.json",
    )
    parser.add_argument("--sample-size", type=int, default=30)
    args = parser.parse_args()

    res = run_benchmark(args.benchmark_csv, args.output_json, args.sample_size)
    print(json.dumps(res, indent=2))
