"""Evaluate occupation-filtered RAG retrieval Recall@k on O*NET occupations."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_job_analyzer.config import get_settings  # noqa: E402
from ai_job_analyzer.data_loader import load_onet_datasets  # noqa: E402
from ai_job_analyzer.rag import ONETRagStore  # noqa: E402


def evaluate_rag(sample_size: int = 20, top_k: int = 5) -> dict:
    settings = get_settings()
    datasets = load_onet_datasets(settings.data_dir)
    store = ONETRagStore(index_dir=settings.rag_index_dir)
    store.ensure_ready(datasets, rebuild=False)

    occ = datasets.occupation_data.head(sample_size)
    hits = 0
    total = len(occ)

    for _, row in occ.iterrows():
        code = str(row["O*NET-SOC Code"])
        title = str(row["Title"])
        docs = store.retrieve(query=title, onet_code=code, top_k=top_k)
        if docs and all(d["onet_code"] == code for d in docs):
            hits += 1

    return {
        "total_documents": len(store.documents),
        "faiss_enabled": store.index is not None,
        "sample_size": total,
        "top_k": top_k,
        "occupation_filter_accuracy": round(hits / max(1, total), 4),
    }


if __name__ == "__main__":
    print(json.dumps(evaluate_rag(), indent=2))
