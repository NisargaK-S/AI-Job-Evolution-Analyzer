"""End-to-end analysis pipeline coordinating data, matching, RAG, LLM, scoring, and stage timings."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

import pandas as pd

from .careers import recommend_adjacent_careers
from .config import Settings, get_settings
from .data_loader import ONETDatasets, load_onet_datasets
from .llm_client import LLMClient
from .matcher import resolve_job_title
from .rag import ONETRagStore
from .report import create_report
from .resources import get_learning_resources
from .scoring import calculate_exposure_scores, compute_score_breakdown
from .skills import analyze_skill_gaps
from .task_analysis import build_role_tasks, score_tasks_with_llm

logger = logging.getLogger(__name__)


def _load_embedder(model_name: str) -> Any | None:
    try:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(model_name)
    except Exception as exc:
        logger.warning("Could not load SentenceTransformer '%s': %s", model_name, exc)
        return None


@dataclass
class AnalysisResult:
    report_html: str
    analysis_df: pd.DataFrame
    skills_df: pd.DataFrame
    careers_df: pd.DataFrame
    resources: list[dict[str, Any]]
    overall_score: float | None
    resolution: dict[str, Any]
    metadata: dict[str, Any]


class JobEvolutionPipeline:
    """Stateful pipeline holding loaded datasets, cached embedder, RAG store, and LLM client."""

    def __init__(
        self,
        settings: Settings | None = None,
        datasets: ONETDatasets | None = None,
        embedder: Any | None = None,
        llm_client: LLMClient | None = None,
        rag_store: ONETRagStore | None = None,
        init_rag: bool = True,
        load_embedder: bool = True,
    ) -> None:
        self.settings = settings or get_settings()

        t0 = time.perf_counter()
        self.datasets = datasets or load_onet_datasets(self.settings.data_dir)
        t_data = time.perf_counter() - t0

        t1 = time.perf_counter()
        if embedder is not None:
            self.embedder = embedder
        elif load_embedder:
            self.embedder = _load_embedder(self.settings.embedding_model_name)
        else:
            self.embedder = None
        t_emb = time.perf_counter() - t1

        self.llm_client = llm_client or LLMClient(self.settings)

        t2 = time.perf_counter()
        self.rag_store = rag_store or ONETRagStore(
            index_dir=self.settings.rag_index_dir,
            embedding_model_name=self.settings.embedding_model_name,
            embedder=self.embedder,
        )
        if init_rag:
            self.rag_store.ensure_ready(self.datasets, rebuild=False)
        t_rag_init = time.perf_counter() - t2

        self.init_timings_s = {
            "data_loading_s": round(t_data, 3),
            "embedder_init_s": round(t_emb, 3),
            "rag_init_s": round(t_rag_init, 3),
        }

    def suggest_occupations(self, job_role: str) -> dict[str, Any]:
        """Return top-3 O*NET occupation candidates for user confirmation."""
        return resolve_job_title(
            job_input=job_role,
            datasets=self.datasets,
            embedder=self.embedder,
        )

    def analyze(
        self,
        job_role: str,
        job_description: str = "",
        current_skills: str = "",
        confirmed_onet_code: str | None = None,
        confirmed_onet_title: str | None = None,
        force_custom: bool = False,
    ) -> AnalysisResult:
        """Run the full job evolution analysis pipeline with per-stage timing."""
        t_total_start = time.perf_counter()

        # 1. Input validation
        t0 = time.perf_counter()
        role_clean = str(job_role or "").strip()
        desc_clean = str(job_description or "").strip()
        skills_clean = str(current_skills or "").strip()
        t_validation = time.perf_counter() - t0

        # 2. Occupation matching
        t0 = time.perf_counter()
        if force_custom:
            resolution: dict[str, Any] = {
                "status": "generic",
                "needs_confirmation": False,
                "input_title": role_clean,
                "onet_title": None,
                "onet_code": None,
                "match_score": 0.0,
                "candidates": [],
            }
        elif confirmed_onet_code:
            resolution = {
                "status": "matched",
                "needs_confirmation": False,
                "input_title": role_clean,
                "onet_title": confirmed_onet_title or role_clean,
                "onet_code": confirmed_onet_code,
                "match_score": 1.0,
                "candidates": [],
            }
        else:
            resolution = self.suggest_occupations(role_clean)
        t_matching = time.perf_counter() - t0

        onet_code = (
            resolution.get("onet_code")
            if resolution.get("status") in {"matched", "ambiguous"}
            else None
        )

        # 3. RAG retrieval + Task building + LLM/fallback signal extraction
        t_rag_start = time.perf_counter()
        rag_query = resolution.get("onet_title") or role_clean
        rag_docs = self.rag_store.retrieve(query=rag_query, onet_code=onet_code, top_k=5)
        rag_context = "\n".join(d["text"] for d in rag_docs)[:6000] if rag_docs else ""
        t_rag = time.perf_counter() - t_rag_start

        t0 = time.perf_counter()
        tasks_df, task_source = build_role_tasks(
            role=role_clean,
            onet_code=onet_code,
            datasets=self.datasets,
            job_description=desc_clean,
            llm_client=self.llm_client,
            max_tasks=self.settings.max_tasks_per_role,
            rag_context=rag_context,
        )

        signals_df = score_tasks_with_llm(
            role=role_clean,
            tasks_df=tasks_df,
            rag_context=rag_context,
            llm_client=self.llm_client,
        )
        t_task_analysis = time.perf_counter() - t0

        # 4. Deterministic scoring
        t0 = time.perf_counter()
        analysis_df, overall_score = calculate_exposure_scores(tasks_df, signals_df)
        t_scoring = time.perf_counter() - t0

        # 5. Skill-gap analysis
        t0 = time.perf_counter()
        skills_df, coverage_notes = analyze_skill_gaps(
            role=role_clean,
            task_df=analysis_df,
            user_skills_text=skills_clean,
            datasets=self.datasets,
            onet_code=onet_code,
            embedder=self.embedder,
            llm_client=self.llm_client,
            have_threshold=self.settings.skill_have_threshold,
            partial_threshold=self.settings.skill_partial_threshold,
            max_skills=self.settings.max_skills_per_role,
        )
        t_skills = time.perf_counter() - t0

        # 6. Career recommendations (uses cached profile embeddings)
        t0 = time.perf_counter()
        careers_df = recommend_adjacent_careers(
            role=role_clean,
            datasets=self.datasets,
            onet_code=onet_code,
            skills_df=skills_df,
            embedder=self.embedder,
            top_k=5,
            cache_dir=self.settings.cache_dir,
        )
        t_careers = time.perf_counter() - t0

        # 7. Learning resources
        t0 = time.perf_counter()
        resource_role = resolution.get("onet_title") or role_clean
        resources = get_learning_resources(
            role=resource_role,
            skills_df=skills_df,
            settings=self.settings,
            max_skills=self.settings.max_learning_skills,
        )
        t_resources = time.perf_counter() - t0

        llm_used = (
            not analysis_df.empty
            and "Signal_Status" in analysis_df.columns
            and (analysis_df["Signal_Status"] == "LLM").any()
        )
        total_tasks = len(analysis_df)
        tasks_included = (
            int(analysis_df["Included_In_Aggregate"].sum())
            if not analysis_df.empty and "Included_In_Aggregate" in analysis_df.columns
            else int(analysis_df["Exposure_Score"].notna().sum()) if not analysis_df.empty else 0
        )
        tasks_excluded = max(0, total_tasks - tasks_included)
        pct_included = round(100.0 * tasks_included / total_tasks, 1) if total_tasks else 0.0
        pct_excluded = round(100.0 * tasks_excluded / total_tasks, 1) if total_tasks else 0.0

        prov_col = (
            analysis_df["Task_Provenance"].astype(str)
            if not analysis_df.empty and "Task_Provenance" in analysis_df.columns
            else pd.Series([], dtype=str)
        )
        official_mask = prov_col == "O*NET Official Task"
        ai_supp_mask = prov_col == "AI-Generated Supplementary Task"
        offline_tmpl_mask = prov_col == "Offline Template Task (No O*NET Tasks)"

        official_total = int(official_mask.sum()) if total_tasks else 0
        ai_supp_total = int(ai_supp_mask.sum()) if total_tasks else 0
        offline_tmpl_total = int(offline_tmpl_mask.sum()) if total_tasks else 0
        tasks_supplemented = ai_supp_total + offline_tmpl_total

        if official_total > 0 and "Ratings_Source" in analysis_df.columns and "Importance" in analysis_df.columns:
            imp_vals = pd.to_numeric(analysis_df.loc[official_mask, "Importance"], errors="coerce")
            rat_src = analysis_df.loc[official_mask, "Ratings_Source"].astype(str)
            official_rated = int((rat_src.eq("O*NET task_ratings.csv") & imp_vals.notna() & (imp_vals > 0)).sum())
        else:
            official_rated = 0

        pct_official_rated = (
            round(100.0 * official_rated / official_total, 1) if official_total > 0 else 0.0
        )

        score_breakdown = compute_score_breakdown(analysis_df)

        if official_total == 0:
            source_completeness_status = "no_official_tasks"
        elif official_rated == official_total:
            source_completeness_status = "official_tasks_and_ratings_present"
        elif official_rated > 0:
            source_completeness_status = "partial_onet_ratings"
        else:
            source_completeness_status = "missing_onet_ratings"

        rag_has_faiss = self.rag_store.index is not None and self.rag_store.embedder is not None
        rag_has_docs = bool(self.rag_store.documents)
        rag_mode = (
            "faiss"
            if rag_has_faiss
            else ("metadata_fallback" if (rag_has_docs and onet_code) else "unavailable")
        )
        rag_usage = {
            "rag_available": bool(rag_has_faiss or rag_has_docs),
            "rag_mode": rag_mode,
            "metadata_only_fallback": bool(not rag_has_faiss and rag_has_docs and onet_code),
            "rag_docs_retrieved": len(rag_docs),
            "rag_used_for_supplementation": bool(ai_supp_total > 0 and bool(rag_context)),
            "rag_used_for_classification": bool(llm_used and bool(rag_context)),
        }

        classification_coverage = {
            "total_tasks": total_tasks,
            "tasks_included": tasks_included,
            "tasks_excluded": tasks_excluded,
            "pct_included": pct_included,
            "pct_excluded": pct_excluded,
        }
        onet_rating_coverage = {
            "official_tasks_total": official_total,
            "official_tasks_rated": official_rated,
            "pct_official_rated": pct_official_rated,
            "weighting_basis": score_breakdown["weighting_basis"],
            "source_completeness_status": source_completeness_status,
            "source_completeness_note": (
                "O*NET task_statements.csv completeness beyond listed records is unknown; "
                "small official task counts are not treated as missing data."
            ),
        }
        task_provenance_summary = {
            "official_onet_tasks": official_total,
            "pct_official": round(100.0 * official_total / total_tasks, 1) if total_tasks else 0.0,
            "ai_supplementary_tasks": ai_supp_total,
            "pct_ai_supplementary": round(100.0 * ai_supp_total / total_tasks, 1) if total_tasks else 0.0,
            "offline_template_tasks": offline_tmpl_total,
            "pct_offline_template": round(100.0 * offline_tmpl_total / total_tasks, 1) if total_tasks else 0.0,
        }
        task_coverage_summary = {
            **classification_coverage,
            "tasks_supplemented": tasks_supplemented,
            "pct_supplemented": round(100.0 * tasks_supplemented / total_tasks, 1) if total_tasks else 0.0,
            "incomplete_evidence": bool(
                tasks_excluded > 0
                or tasks_supplemented > 0
                or source_completeness_status in {"partial_onet_ratings", "missing_onet_ratings"}
            ),
        }
        evidence_summary = {
            "classification_coverage": classification_coverage,
            "onet_rating_coverage": onet_rating_coverage,
            "task_provenance_summary": task_provenance_summary,
            "score_breakdown": score_breakdown,
            "rag_usage": rag_usage,
        }

        # 8. Report generation
        t0 = time.perf_counter()
        report_html = create_report(
            role=role_clean,
            resolution=resolution,
            task_source=task_source,
            analysis_df=analysis_df,
            overall_score=overall_score,
            skills_df=skills_df,
            careers_df=careers_df,
            resources=resources,
            user_skills=skills_clean,
            coverage_notes=coverage_notes,
            evidence_summary=evidence_summary,
        )
        t_report = time.perf_counter() - t0
        t_total = time.perf_counter() - t_total_start

        timings_s = {
            **self.init_timings_s,
            "input_validation_s": round(t_validation, 4),
            "occupation_matching_s": round(t_matching, 4),
            "rag_retrieval_s": round(t_rag, 4),
            "task_analysis_s": round(t_task_analysis, 4),
            "scoring_s": round(t_scoring, 4),
            "skill_gap_analysis_s": round(t_skills, 4),
            "career_recommendations_s": round(t_careers, 4),
            "learning_resources_s": round(t_resources, 4),
            "report_generation_s": round(t_report, 4),
            "total_analysis_s": round(t_total, 4),
        }

        metadata = {
            "role": role_clean,
            "match_status": resolution.get("status"),
            "onet_title": resolution.get("onet_title"),
            "onet_code": onet_code,
            "task_source": task_source,
            "ratings_source": (
                str(analysis_df["Ratings_Source"].iloc[0])
                if not analysis_df.empty and "Ratings_Source" in analysis_df.columns
                else "N/A"
            ),
            "signal_mode": "LLM" if llm_used else "Deterministic fallback",
            "rag_docs_used": len(rag_docs),
            "overall_score": overall_score,
            "official_only_score": score_breakdown["official_only_score"],
            "blended_score": score_breakdown["blended_score"],
            "score_composition": score_breakdown["score_composition"],
            "tasks_analyzed": len(analysis_df),
            "task_coverage_summary": task_coverage_summary,
            "classification_coverage": classification_coverage,
            "onet_rating_coverage": onet_rating_coverage,
            "task_provenance_summary": task_provenance_summary,
            "rag_usage": rag_usage,
            "skills_analyzed": len(skills_df),
            "careers_recommended": len(careers_df),
            "learning_resources_found": len(resources),
            "timings_s": timings_s,
        }

        return AnalysisResult(
            report_html=report_html,
            analysis_df=analysis_df,
            skills_df=skills_df,
            careers_df=careers_df,
            resources=resources,
            overall_score=overall_score,
            resolution=resolution,
            metadata=metadata,
        )
