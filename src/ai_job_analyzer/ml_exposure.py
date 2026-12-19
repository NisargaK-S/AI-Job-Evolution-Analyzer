"""Controlled inference wrapper for the finalized Eloundou human-rated occupation exposure model."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np

from .data_loader import ONETDatasets, get_onet_tasks_with_ratings

logger = logging.getLogger(__name__)

MIN_DESCRIPTION_CHARS = 60
MIN_DESCRIPTION_WORDS = 10
MIN_TOTAL_WORDS = 12

DEFAULT_ARTIFACT_REL_PATH = (
    Path("artifacts") / "ml_exposure" / "eloundou_human_beta" / "model_full_refit.joblib"
)

REQUIRED_ARTIFACT_KEYS = {
    "model",
    "best_model_name",
    "embedding_model",
    "embedding_dimension",
    "normalize_embeddings",
    "max_tasks",
    "target_definition",
    "target_scale",
    "prediction_clipping_range",
    "n_train",
    "source_dataset_and_provenance",
}


def build_canonical_occupation_text(
    title: str,
    description: str = "",
    tasks: list[str] | None = None,
    max_tasks: int = 10,
) -> str:
    """
    Build deterministic canonical occupation text matching ml_data_prep.py:
    '{title}. {description} Tasks: {space-joined tasks}' (omitting empty parts).
    """
    clean_title = str(title or "").strip()
    clean_desc = str(description or "").strip()
    seen: set[str] = set()
    clean_tasks: list[str] = []
    for raw_task in tasks or []:
        t = str(raw_task or "").strip()
        if not t or t in seen:
            continue
        seen.add(t)
        clean_tasks.append(t)
        if len(clean_tasks) >= max_tasks:
            break

    if not clean_title and not clean_desc and not clean_tasks:
        raise ValueError("Cannot build occupation text from empty title, description, and tasks.")

    text = f"{clean_title}. {clean_desc}" if (clean_title and clean_desc) else (clean_title or clean_desc)
    if clean_tasks:
        text += f" Tasks: {' '.join(clean_tasks)}"
    return text.strip()


def validate_occupation_input(
    title: str,
    description: str = "",
    tasks: list[str] | None = None,
    max_tasks: int = 10,
) -> tuple[bool, str | None]:
    """
    Validate that occupation input contains sufficient occupational context
    beyond a bare job title before invoking ML inference.
    """
    clean_title = str(title or "").strip()
    clean_desc = str(description or "").strip()
    clean_tasks = [str(t).strip() for t in (tasks or []) if str(t).strip()][:max_tasks]

    if len(clean_title) < 2:
        return False, "Occupation title is empty or too short for ML estimation."

    if not clean_tasks and (
        len(clean_desc) < MIN_DESCRIPTION_CHARS
        or len(clean_desc.split()) < MIN_DESCRIPTION_WORDS
    ):
        return (
            False,
            f"Short input rejected: input lacks task statements or a substantive description "
            f"(>= {MIN_DESCRIPTION_CHARS} chars and >= {MIN_DESCRIPTION_WORDS} words) required for ML estimation.",
        )

    canonical = build_canonical_occupation_text(
        title=clean_title,
        description=clean_desc,
        tasks=clean_tasks,
        max_tasks=max_tasks,
    )
    if len(canonical.split()) < MIN_TOTAL_WORDS:
        return (
            False,
            f"Short input rejected: combined occupational text has fewer than {MIN_TOTAL_WORDS} words.",
        )
    return True, None


class MLExposureEstimator:
    """Failure-safe occupation-level ML exposure estimator reusing the pipeline embedder."""

    def __init__(
        self,
        artifact_path: Path | None = None,
        repo_root: Path | None = None,
    ) -> None:
        base_root = repo_root or Path(__file__).resolve().parents[2]
        self.artifact_path = artifact_path or (base_root / DEFAULT_ARTIFACT_REL_PATH)
        self.artifact: dict[str, Any] | None = None
        self.load_error: str | None = None
        self._load_artifact()

    def _load_artifact(self) -> None:
        """Load and validate the serialized model artifact without crashing."""
        try:
            import joblib
        except Exception as exc:  # pragma: no cover
            self.load_error = f"joblib unavailable: {exc}"
            logger.warning("ML exposure model disabled (%s)", self.load_error)
            return

        if not self.artifact_path.exists():
            self.load_error = f"Model artifact not found at {self.artifact_path}"
            logger.warning("ML exposure model disabled (%s)", self.load_error)
            return

        try:
            loaded = joblib.load(self.artifact_path)
        except Exception as exc:
            self.load_error = f"Failed to load model artifact: {exc}"
            logger.warning("ML exposure model disabled (%s)", self.load_error)
            return

        if not isinstance(loaded, dict):
            self.load_error = "Invalid model artifact format (expected dict)."
            logger.warning("ML exposure model disabled (%s)", self.load_error)
            return

        missing = REQUIRED_ARTIFACT_KEYS - set(loaded.keys())
        if missing:
            self.load_error = f"Model artifact missing required metadata keys: {sorted(missing)}"
            logger.warning("ML exposure model disabled (%s)", self.load_error)
            return

        model = loaded.get("model")
        if model is None or not hasattr(model, "predict"):
            self.load_error = "Model artifact does not contain a valid predictor."
            logger.warning("ML exposure model disabled (%s)", self.load_error)
            return

        clip_range = loaded.get("prediction_clipping_range")
        if not (
            isinstance(clip_range, (list, tuple))
            and len(clip_range) == 2
            and float(clip_range[0]) < float(clip_range[1])
        ):
            self.load_error = "Invalid prediction_clipping_range in model artifact."
            logger.warning("ML exposure model disabled (%s)", self.load_error)
            return

        self.artifact = loaded
        self.load_error = None

    def _unavailable_result(
        self,
        reason: str,
        is_onet_backed: bool = False,
        ood_max_similarity: float | None = None,
        ood_threshold: float | None = None,
    ) -> dict[str, Any]:
        art = self.artifact or {}
        return {
            "available": False,
            "status": "unavailable",
            "score": None,
            "raw_score": None,
            "model_name": str(art.get("best_model_name", "ridge")),
            "source": "Eloundou et al. (2023)",
            "target_definition": str(
                art.get("target_definition", "Eloundou et al. (2023), human_rating_beta = E1 + 0.5 * E2")
            ),
            "target_scale": str(art.get("target_scale", "0-100")),
            "scope": "US O*NET 31.0 occupation data",
            "n_train": int(art.get("n_train", 0)),
            "is_onet_backed": is_onet_backed,
            "ood_max_similarity": ood_max_similarity,
            "ood_threshold": ood_threshold,
            "reason": reason,
        }

    def predict_occupation_exposure(
        self,
        title: str,
        description: str = "",
        tasks: list[str] | None = None,
        datasets: ONETDatasets | None = None,
        onet_code: str | None = None,
        embedder: Any | None = None,
    ) -> dict[str, Any]:
        """
        Estimate occupation-level AI exposure (0-100) using the already-loaded embedder.
        Never instantiates a second SentenceTransformer or raises on inference/artifact failures.
        """
        is_onet_backed = bool(onet_code)
        if self.artifact is None:
            return self._unavailable_result(
                self.load_error or "ML exposure model artifact is unavailable.",
                is_onet_backed=is_onet_backed,
            )

        if embedder is None or not hasattr(embedder, "encode"):
            return self._unavailable_result(
                "Embedding model unavailable or disabled.",
                is_onet_backed=is_onet_backed,
            )

        max_tasks = int(self.artifact["max_tasks"])
        resolved_title = str(title or "").strip()
        resolved_desc = str(description or "").strip()
        resolved_tasks: list[str] = list(tasks or [])

        if onet_code and datasets is not None:
            occ_df = datasets.occupation_data
            if not occ_df.empty and "O*NET-SOC Code" in occ_df.columns:
                matches = occ_df[occ_df["O*NET-SOC Code"].astype(str).str.strip() == str(onet_code).strip()]
                if not matches.empty:
                    row = matches.iloc[0]
                    resolved_title = str(row.get("Title") or resolved_title).strip()
                    resolved_desc = str(row.get("Description") or resolved_desc).strip()
            tasks_df = get_onet_tasks_with_ratings(datasets, str(onet_code).strip(), max_tasks=max_tasks)
            if not tasks_df.empty and "Task" in tasks_df.columns:
                resolved_tasks = [str(t).strip() for t in tasks_df["Task"].tolist() if str(t).strip()]

        is_valid, invalid_reason = validate_occupation_input(
            title=resolved_title,
            description=resolved_desc,
            tasks=resolved_tasks,
            max_tasks=max_tasks,
        )
        if not is_valid:
            return self._unavailable_result(
                invalid_reason or "Insufficient occupational input.",
                is_onet_backed=is_onet_backed,
            )

        try:
            canonical_text = build_canonical_occupation_text(
                title=resolved_title,
                description=resolved_desc,
                tasks=resolved_tasks,
                max_tasks=max_tasks,
            )
        except ValueError as exc:
            return self._unavailable_result(str(exc), is_onet_backed=is_onet_backed)

        try:
            emb = embedder.encode(
                [canonical_text],
                convert_to_numpy=True,
                normalize_embeddings=bool(self.artifact["normalize_embeddings"]),
                show_progress_bar=False,
            )
            emb_arr = np.asarray(emb, dtype="float32")
        except Exception as exc:
            logger.warning("ML exposure embedding failed: %s", exc)
            return self._unavailable_result(
                f"Embedding generation failed: {exc}",
                is_onet_backed=is_onet_backed,
            )

        expected_dim = int(self.artifact["embedding_dimension"])
        if emb_arr.ndim == 1:
            emb_arr = emb_arr.reshape(1, -1)
        if emb_arr.shape != (1, expected_dim) or not np.all(np.isfinite(emb_arr)):
            return self._unavailable_result(
                f"Invalid embedding shape {emb_arr.shape} or non-finite values.",
                is_onet_backed=is_onet_backed,
            )

        ood_max_sim: float | None = None
        ood_threshold: float | None = None
        if "train_embeddings" in self.artifact and "ood_similarity_threshold" in self.artifact:
            train_embs = np.asarray(self.artifact["train_embeddings"], dtype="float32")
            ood_threshold = round(float(self.artifact["ood_similarity_threshold"]), 4)
            if train_embs.ndim == 2 and train_embs.shape[1] == expected_dim and len(train_embs) > 0:
                ood_max_sim = round(float(np.max(emb_arr @ train_embs.T)), 4)
                if ood_max_sim < ood_threshold:
                    return self._unavailable_result(
                        f"Out-of-distribution input rejected: max cosine similarity ({ood_max_sim:.3f}) "
                        f"to training occupations is below the conservative leave-family-out support boundary ({ood_threshold:.4f}).",
                        is_onet_backed=is_onet_backed,
                        ood_max_similarity=ood_max_sim,
                        ood_threshold=ood_threshold,
                    )

        try:
            raw_pred = float(self.artifact["model"].predict(emb_arr)[0])
        except Exception as exc:
            logger.warning("ML exposure prediction failed: %s", exc)
            return self._unavailable_result(
                f"Model prediction failed: {exc}",
                is_onet_backed=is_onet_backed,
            )

        if not np.isfinite(raw_pred):
            return self._unavailable_result(
                "Model produced a non-finite prediction.",
                is_onet_backed=is_onet_backed,
            )

        lo, hi = (float(self.artifact["prediction_clipping_range"][0]), float(self.artifact["prediction_clipping_range"][1]))
        clipped_pred = float(np.clip(raw_pred, lo, hi))

        return {
            "available": True,
            "status": "available",
            "score": round(clipped_pred, 2),
            "raw_score": round(raw_pred, 4),
            "model_name": str(self.artifact["best_model_name"]),
            "source": "Eloundou et al. (2023)",
            "target_definition": str(self.artifact["target_definition"]),
            "target_scale": str(self.artifact["target_scale"]),
            "scope": "US O*NET 31.0 occupation data",
            "n_train": int(self.artifact["n_train"]),
            "is_onet_backed": is_onet_backed,
            "ood_max_similarity": ood_max_sim,
            "ood_threshold": ood_threshold,
            "reason": None,
        }
