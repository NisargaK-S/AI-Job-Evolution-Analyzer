"""Tests for primary ML exposure scoring, short-input/OOD validation, fallbacks, and report rendering."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd

from ai_job_analyzer.config import get_settings
from ai_job_analyzer.data_loader import load_onet_datasets
from ai_job_analyzer.ml_exposure import (
    MLExposureEstimator,
    build_canonical_occupation_text,
    validate_occupation_input,
)
from ai_job_analyzer.pipeline import JobEvolutionPipeline
from ai_job_analyzer.report import create_report


class _UnitNormEmbedder:
    """Deterministic lightweight embedder stub returning unit-norm 384-d vectors."""

    def __init__(self, dim: int = 384, custom_vec: np.ndarray | None = None) -> None:
        self.dim = dim
        self.custom_vec = custom_vec
        self.calls: list[list[str]] = []

    def encode(self, texts, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False):
        self.calls.append(list(texts))
        if self.custom_vec is not None:
            vec = np.tile(self.custom_vec.reshape(1, -1), (len(texts), 1)).astype("float32")
        else:
            vec = np.ones((len(texts), self.dim), dtype="float32")
        if normalize_embeddings:
            norms = np.linalg.norm(vec, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            vec = vec / norms
        return vec


class _FailingEmbedder:
    def encode(self, *args, **kwargs):
        raise RuntimeError("Simulated embedder failure")


class _BadShapeEmbedder:
    def encode(self, texts, **kwargs):
        return np.ones((len(texts), 12), dtype="float32")


class _ConstantPredictor:
    def __init__(self, value: float) -> None:
        self.value = value

    def predict(self, X):
        return np.full((len(X),), self.value, dtype=float)


def _write_test_artifact(
    path: Path,
    predictor,
    train_embeddings: np.ndarray | None = None,
    ood_threshold: float | None = None,
) -> None:
    payload = {
        "model": predictor,
        "best_model_name": "ridge",
        "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
        "embedding_dimension": 384,
        "normalize_embeddings": True,
        "max_tasks": 10,
        "target_definition": "Eloundou et al. (2023), human_rating_beta = E1 + 0.5 * E2",
        "target_scale": "0-100",
        "prediction_clipping_range": [0.0, 100.0],
        "n_train": 923,
        "source_dataset_and_provenance": {"source_file": "eloundou_occ_level.csv"},
    }
    if train_embeddings is not None:
        payload["train_embeddings"] = train_embeddings
    if ood_threshold is not None:
        payload["ood_similarity_threshold"] = ood_threshold
    joblib.dump(payload, path)


def test_ml_exposure_valid_artifact_and_embedder_reuse():
    settings = get_settings()
    datasets = load_onet_datasets(settings.data_dir)
    est = MLExposureEstimator(repo_root=settings.repo_root)
    assert est.artifact is not None, f"Expected valid artifact, got {est.load_error}"

    # Use an actual training embedding direction so OOD check passes deterministically
    train_vec = est.artifact["train_embeddings"][0]
    embedder = _UnitNormEmbedder(dim=384, custom_vec=train_vec)
    with patch("sentence_transformers.SentenceTransformer", side_effect=AssertionError("Must not instantiate")):
        res = est.predict_occupation_exposure(
            title="Data Scientists",
            datasets=datasets,
            onet_code="15-2051.00",
            embedder=embedder,
        )

    assert res["available"] is True
    assert res["status"] == "available"
    assert isinstance(res["score"], float)
    assert 0.0 <= res["score"] <= 100.0
    assert res["ood_max_similarity"] is not None
    assert res["ood_threshold"] == 0.4975
    assert res["ood_max_similarity"] >= res["ood_threshold"]
    assert res["source"] == "Eloundou et al. (2023)"
    assert "human_rating_beta" in res["target_definition"]
    assert res["scope"] == "US O*NET 31.0 occupation data"
    assert len(embedder.calls) == 1
    assert "Data Scientists" in embedder.calls[0][0]


def test_short_input_validation_rejects_title_and_very_short_desc():
    ok, reason = validate_occupation_input(title="Data Scientists", description="", tasks=[])
    assert ok is False
    assert "short input" in (reason or "").lower()

    ok_tiny, _ = validate_occupation_input(
        title="Software Engineer",
        description="Builds software and web apps.",
        tasks=[],
    )
    assert ok_tiny is False

    ok_desc, _ = validate_occupation_input(
        title="Data Scientist",
        description="Analyze large datasets, build statistical models, and present actionable insights.",
        tasks=[],
    )
    assert ok_desc is True

    settings = get_settings()
    est = MLExposureEstimator(repo_root=settings.repo_root)
    res = est.predict_occupation_exposure(
        title="Data Scientists",
        description="",
        tasks=[],
        embedder=_UnitNormEmbedder(),
    )
    assert res["available"] is False
    assert res["score"] is None
    assert "short input" in res["reason"].lower()


def test_ood_input_triggers_fallback_at_support_boundary(tmp_path):
    # Orthogonal vector -> cosine similarity = 0.0 < 0.4975
    train_emb = np.zeros((1, 384), dtype="float32")
    train_emb[0, 0] = 1.0
    ood_vec = np.zeros((384,), dtype="float32")
    ood_vec[1] = 1.0

    art_path = tmp_path / "ood_model.joblib"
    _write_test_artifact(
        art_path,
        _ConstantPredictor(55.0),
        train_embeddings=train_emb,
        ood_threshold=0.4975,
    )
    est = MLExposureEstimator(artifact_path=art_path)
    res = est.predict_occupation_exposure(
        title="Quantum Unicorn Wizard",
        description="Cast fictional spells across imaginary dimensions, brew potions, and collect stardust.",
        embedder=_UnitNormEmbedder(custom_vec=ood_vec),
    )
    assert res["available"] is False
    assert res["score"] is None
    assert res["ood_max_similarity"] == 0.0
    assert res["ood_threshold"] == 0.4975
    assert "out-of-distribution" in res["reason"].lower()


def test_ml_exposure_no_embedder_fallback():
    settings = get_settings()
    est = MLExposureEstimator(repo_root=settings.repo_root)
    res = est.predict_occupation_exposure(
        title="Data Scientists",
        description="Analyze complex datasets, build predictive statistical models, and communicate findings.",
        embedder=None,
    )
    assert res["available"] is False
    assert res["score"] is None
    assert "unavailable" in res["reason"].lower()


def test_ml_exposure_missing_and_corrupt_artifact(tmp_path):
    missing_est = MLExposureEstimator(artifact_path=tmp_path / "does_not_exist.joblib")
    res_missing = missing_est.predict_occupation_exposure(
        title="Data Scientists",
        description="Analyze complex datasets, build predictive statistical models, and communicate findings.",
        embedder=_UnitNormEmbedder(),
    )
    assert res_missing["available"] is False
    assert res_missing["score"] is None

    corrupt_path = tmp_path / "corrupt.joblib"
    corrupt_path.write_text("not a valid joblib file", encoding="utf-8")
    corrupt_est = MLExposureEstimator(artifact_path=corrupt_path)
    res_corrupt = corrupt_est.predict_occupation_exposure(
        title="Data Scientists",
        description="Analyze complex datasets, build predictive statistical models, and communicate findings.",
        embedder=_UnitNormEmbedder(),
    )
    assert res_corrupt["available"] is False
    assert res_corrupt["score"] is None


def test_ml_exposure_embedding_failure():
    settings = get_settings()
    est = MLExposureEstimator(repo_root=settings.repo_root)

    res_fail = est.predict_occupation_exposure(
        title="Data Scientists",
        description="Analyze complex datasets, build predictive statistical models, and communicate findings.",
        embedder=_FailingEmbedder(),
    )
    assert res_fail["available"] is False
    assert res_fail["score"] is None

    res_shape = est.predict_occupation_exposure(
        title="Data Scientists",
        description="Analyze complex datasets, build predictive statistical models, and communicate findings.",
        embedder=_BadShapeEmbedder(),
    )
    assert res_shape["available"] is False
    assert res_shape["score"] is None


def test_ml_exposure_non_finite_and_clipping(tmp_path):
    embedder = _UnitNormEmbedder()
    desc = "Analyze financial statements, prepare economic forecasts, and evaluate investment portfolios."

    nan_path = tmp_path / "nan.joblib"
    _write_test_artifact(nan_path, _ConstantPredictor(float("nan")))
    res_nan = MLExposureEstimator(artifact_path=nan_path).predict_occupation_exposure(
        title="Financial Analysts", description=desc, embedder=embedder
    )
    assert res_nan["available"] is False
    assert res_nan["score"] is None

    low_path = tmp_path / "low.joblib"
    _write_test_artifact(low_path, _ConstantPredictor(-12.5))
    res_low = MLExposureEstimator(artifact_path=low_path).predict_occupation_exposure(
        title="Financial Analysts", description=desc, embedder=embedder
    )
    assert res_low["available"] is True
    assert res_low["score"] == 0.0

    high_path = tmp_path / "high.joblib"
    _write_test_artifact(high_path, _ConstantPredictor(118.4))
    res_high = MLExposureEstimator(artifact_path=high_path).predict_occupation_exposure(
        title="Financial Analysts", description=desc, embedder=embedder
    )
    assert res_high["available"] is True
    assert res_high["score"] == 100.0


def test_canonical_text_deduplication_and_limit():
    text = build_canonical_occupation_text(
        title="Analyst",
        description="Analyze data.",
        tasks=["Task A", "Task A", "Task B", "Task C"],
        max_tasks=2,
    )
    assert text == "Analyst. Analyze data. Tasks: Task A Task B"


def test_report_rendering_ml_primary_and_task_fallback():
    analysis_df = pd.DataFrame(
        [
            {
                "Task": "Analyze financial data using software",
                "Exposure_Rank": 1,
                "Exposure_Score": 70.0,
                "Automation_Potential": 4.0,
                "Human_Dependency": 2.0,
                "Classification": "High",
                "Task_Provenance": "O*NET Official Task",
                "Classification_Provenance": "Offline Heuristic Classification",
                "Evidence_Dimensions": "digital",
                "Signal_Status": "Fallback",
                "Ratings_Source": "O*NET task_ratings.csv",
                "Importance": 4.5,
                "rationale": "Digital analysis",
                "Included_In_Aggregate": True,
            }
        ]
    )
    base_kwargs = dict(
        role="Financial Analyst",
        resolution={"status": "matched", "onet_title": "Financial and Investment Analysts", "onet_code": "13-2051.00"},
        task_source="O*NET",
        analysis_df=analysis_df,
        skills_df=pd.DataFrame(),
        careers_df=pd.DataFrame(),
        resources=[],
        user_skills="",
    )

    html_ml = create_report(
        **base_kwargs,
        overall_score=45.0,
        evidence_summary={
            "score_source": "ml_model",
            "task_based_score": 70.0,
            "ml_exposure": {
                "available": True,
                "score": 45.0,
                "model_name": "ridge",
                "scope": "US O*NET 31.0 occupation data",
            },
        },
    )
    assert "45.00/100" in html_ml
    assert "Overall exposure: model estimate for the occupation" in html_ml
    assert "Task breakdown: engine analysis" in html_ml
    assert "Eloundou et al. (2023)" in html_ml
    assert "not a prediction of job loss" in html_ml
    assert "Score divergence caution" in html_ml
    assert "70.00/100" in html_ml

    html_fb = create_report(
        **base_kwargs,
        overall_score=70.0,
        evidence_summary={
            "score_source": "task_based_fallback",
            "task_based_score": 70.0,
            "fallback_reason": "Embedding model unavailable or disabled.",
            "ml_exposure": {
                "available": False,
                "score": None,
                "reason": "Embedding model unavailable or disabled.",
            },
        },
    )
    assert "70.00/100" in html_fb
    assert "Overall exposure: deterministic task-based fallback" in html_fb
    assert "Task breakdown: engine analysis" in html_fb
    assert "Embedding model unavailable or disabled." in html_fb


def test_pipeline_ml_primary_and_fallback_preserve_task_score():
    settings = get_settings()
    datasets = load_onet_datasets(settings.data_dir)

    # 1. Offline / no-embedder -> task_based_fallback
    pipe_no_emb = JobEvolutionPipeline(
        settings=settings,
        datasets=datasets,
        init_rag=False,
        load_embedder=False,
    )
    res_no_emb = pipe_no_emb.analyze(
        job_role="Plumber",
        confirmed_onet_code="47-2152.00",
        confirmed_onet_title="Plumbers, Pipefitters, and Steamfitters",
    )
    assert res_no_emb.metadata["score_source"] == "task_based_fallback"
    assert res_no_emb.overall_score == res_no_emb.metadata["task_based_score"]
    assert res_no_emb.metadata["ml_exposure"]["available"] is False

    # 2. Eligible ML -> ml_model becomes headline overall_score while task_based_score is unchanged
    est = MLExposureEstimator(repo_root=settings.repo_root)
    train_vec = est.artifact["train_embeddings"][0]
    embedder = _UnitNormEmbedder(dim=384, custom_vec=train_vec)
    pipe_with_emb = JobEvolutionPipeline(
        settings=settings,
        datasets=datasets,
        embedder=embedder,
        init_rag=False,
        load_embedder=False,
    )
    res_with_emb = pipe_with_emb.analyze(
        job_role="Plumber",
        confirmed_onet_code="47-2152.00",
        confirmed_onet_title="Plumbers, Pipefitters, and Steamfitters",
    )
    assert res_with_emb.metadata["score_source"] == "ml_model"
    assert res_with_emb.overall_score == res_with_emb.metadata["ml_exposure"]["score"]
    assert res_with_emb.metadata["task_based_score"] == res_no_emb.metadata["task_based_score"]
    assert "Overall exposure: model estimate for the occupation" in res_with_emb.report_html
    assert "Task breakdown: engine analysis" in res_with_emb.report_html

    # 3. Short custom input without O*NET match -> unavailable (no template tasks or fabricated score)
    res_short = pipe_with_emb.analyze(
        job_role="Data Scientist",
        force_custom=True,
    )
    assert res_short.overall_score is None
    assert res_short.metadata["score_source"] == "unavailable"
    assert res_short.analysis_df.empty
