"""Occupation-aware FAISS RAG index across all O*NET occupations with disk persistence."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .data_loader import ONETDatasets

logger = logging.getLogger(__name__)


def _get_faiss() -> Any | None:
    try:
        import faiss

        return faiss
    except Exception as exc:  # pragma: no cover
        logger.warning("FAISS unavailable (%s); using metadata fallback.", type(exc).__name__)
        return None


def build_rag_documents(datasets: ONETDatasets) -> list[dict[str, str]]:
    """
    Create occupation-aware RAG documents from occupation_data, task_statements,
    and software_skills across all available occupations.
    """
    docs: list[dict[str, str]] = []

    if not datasets.occupation_data.empty:
        for _, row in datasets.occupation_data.iterrows():
            code = str(row["O*NET-SOC Code"]).strip()
            title = str(row["Title"]).strip()
            desc = str(row["Description"]).strip()
            if code and title:
                docs.append(
                    {
                        "onet_code": code,
                        "title": title,
                        "doc_type": "occupation",
                        "text": f"Occupation: {title} ({code}). Description: {desc}",
                    }
                )

    if not datasets.task_statements.empty:
        tasks = datasets.task_statements.drop_duplicates(subset=["O*NET-SOC Code", "Task"])
        for _, row in tasks.iterrows():
            code = str(row["O*NET-SOC Code"]).strip()
            title = str(row["Title"]).strip()
            task = str(row["Task"]).strip()
            if code and task:
                docs.append(
                    {
                        "onet_code": code,
                        "title": title,
                        "doc_type": "task",
                        "text": f"Occupation: {title} ({code}). Task: {task}",
                    }
                )

    if not datasets.software_skills.empty:
        grouped = datasets.software_skills.groupby("O*NET-SOC Code")
        for code, group in grouped:
            code_str = str(code).strip()
            title = str(group["Title"].iloc[0]).strip()
            examples = list(
                dict.fromkeys(
                    str(x).strip()
                    for x in group["Workplace Example"].tolist()
                    if str(x).strip()
                )
            )[:20]
            if code_str and examples:
                docs.append(
                    {
                        "onet_code": code_str,
                        "title": title,
                        "doc_type": "software",
                        "text": (
                            f"Occupation: {title} ({code_str}). "
                            f"Software & Technologies: {', '.join(examples)}."
                        ),
                    }
                )

    return docs


class ONETRagStore:
    """Persistent FAISS-backed RAG store with occupation-code filtering."""

    def __init__(
        self,
        index_dir: Path,
        embedding_model_name: str = "all-MiniLM-L6-v2",
        embedder: Any | None = None,
    ) -> None:
        self.index_dir = Path(index_dir)
        self.embedding_model_name = embedding_model_name
        self.embedder = embedder
        self.index: Any | None = None
        self.documents: list[dict[str, str]] = []

    @property
    def _index_path(self) -> Path:
        return self.index_dir / "onet.faiss"

    @property
    def _meta_path(self) -> Path:
        return self.index_dir / "metadata.json"

    @property
    def _manifest_path(self) -> Path:
        return self.index_dir / "manifest.json"

    def is_cache_valid(self) -> bool:
        if not (
            self._index_path.exists()
            and self._meta_path.exists()
            and self._manifest_path.exists()
        ):
            return False
        try:
            manifest = json.loads(self._manifest_path.read_text(encoding="utf-8"))
            if manifest.get("embedding_model") != self.embedding_model_name:
                return False
            if int(manifest.get("doc_count", 0)) <= 0:
                return False
            return True
        except Exception:
            return False

    def load(self) -> bool:
        """Load persisted FAISS index and metadata if valid."""
        if not self.is_cache_valid():
            return False
        faiss = _get_faiss()
        if faiss is None:
            return False
        try:
            self.index = faiss.read_index(str(self._index_path))
            self.documents = json.loads(self._meta_path.read_text(encoding="utf-8"))
            if self.index.ntotal != len(self.documents):
                logger.warning("FAISS index size mismatch with metadata; invalidating.")
                self.index = None
                self.documents = []
                return False
            return True
        except Exception as exc:
            logger.warning("Failed to load persisted RAG index: %s", exc)
            self.index = None
            self.documents = []
            return False

    def build(self, datasets: ONETDatasets, save: bool = True) -> bool:
        """Build FAISS index from O*NET datasets and persist to disk."""
        self.documents = build_rag_documents(datasets)
        if not self.documents:
            return False

        faiss = _get_faiss()
        if faiss is None or self.embedder is None:
            logger.info(
                "FAISS or embedder unavailable; RAG store will use metadata-only filtering."
            )
            return False

        texts = [d["text"] for d in self.documents]
        embeddings = self.embedder.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        embeddings = np.asarray(embeddings, dtype="float32")
        if embeddings.ndim != 2 or embeddings.shape[0] != len(self.documents):
            raise ValueError("RAG embedding shape mismatch.")

        dim = embeddings.shape[1]
        index = faiss.IndexFlatIP(dim)
        index.add(embeddings)
        self.index = index

        if save:
            self.index_dir.mkdir(parents=True, exist_ok=True)
            faiss.write_index(index, str(self._index_path))
            self._meta_path.write_text(
                json.dumps(self.documents), encoding="utf-8"
            )
            manifest = {
                "embedding_model": self.embedding_model_name,
                "doc_count": len(self.documents),
                "dimension": dim,
                "occupation_count": len({d["onet_code"] for d in self.documents}),
            }
            self._manifest_path.write_text(
                json.dumps(manifest, indent=2), encoding="utf-8"
            )
        return True

    def ensure_ready(self, datasets: ONETDatasets, rebuild: bool = False) -> None:
        """Load cached index or build if missing/rebuild requested."""
        if not rebuild and self.load():
            return
        if not self.documents:
            self.documents = build_rag_documents(datasets)
        if self.embedder is not None and _get_faiss() is not None:
            self.build(datasets, save=True)

    def retrieve(
        self,
        query: str,
        onet_code: str | None = None,
        top_k: int = 5,
        min_score: float = 0.30,
    ) -> list[dict[str, Any]]:
        """
        Retrieve relevant documents, strictly filtered by onet_code when provided.
        Avoids returning low-relevance chunks just to fill top_k.
        """
        if not self.documents:
            return []

        if self.index is not None and self.embedder is not None:
            q_emb = self.embedder.encode(
                [query],
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            q_emb = np.asarray(q_emb, dtype="float32")

            search_k = min(len(self.documents), max(top_k * 20, 100) if onet_code else top_k)
            scores, indices = self.index.search(q_emb, search_k)

            results: list[dict[str, Any]] = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < 0 or idx >= len(self.documents):
                    continue
                if float(score) < min_score:
                    continue
                doc = self.documents[idx]
                if onet_code and doc["onet_code"] != str(onet_code):
                    continue
                results.append({**doc, "score": float(score)})
                if len(results) >= top_k:
                    break

            return results

        # Metadata-only fallback ONLY when FAISS/embedder is unavailable
        if onet_code:
            filtered = [
                {**d, "score": 1.0}
                for d in self.documents
                if d["onet_code"] == str(onet_code)
            ]
            return filtered[:top_k]

        return []

    def get_context_text(
        self,
        query: str,
        onet_code: str | None = None,
        top_k: int = 5,
        max_chars: int = 6000,
    ) -> str:
        """Format retrieved documents into a compact context string."""
        docs = self.retrieve(query=query, onet_code=onet_code, top_k=top_k)
        if not docs:
            return ""
        return "\n".join(d["text"] for d in docs)[:max_chars]
