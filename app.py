"""Gradio application entrypoint for AI Job Evolution Analyzer."""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import gradio as gr
import pandas as pd

# Ensure src/ is importable when running `python app.py` from repo root
REPO_ROOT = Path(__file__).resolve().parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_job_analyzer.config import get_settings  # noqa: E402
from ai_job_analyzer.pipeline import JobEvolutionPipeline  # noqa: E402

CUSTOM_OPTION = "None of these — analyze as a custom occupation"

_PIPELINE: JobEvolutionPipeline | None = None


def get_pipeline() -> JobEvolutionPipeline:
    """Lazily initialize and cache the application pipeline."""
    global _PIPELINE
    if _PIPELINE is None:
        settings = get_settings()
        _PIPELINE = JobEvolutionPipeline(settings=settings, init_rag=True)
    return _PIPELINE


def _format_candidate_choice(cand: dict) -> str:
    return (
        f"{cand['onet_title']} ({cand['onet_code']}) "
        f"— score: {cand['similarity_score']:.3f} [{cand['match_type']}]"
    )


def _format_candidate_explanations(
    role: str,
    candidates: list[dict],
    needs_confirmation: bool,
) -> str:
    """Render compact, O*NET-grounded explanations comparing the candidate occupations."""
    if not candidates:
        return (
            f"No suitable O*NET match found for '{role}'. "
            "Select custom analysis below or refine the role title."
        )
    header = (
        f"**Multiple plausible O*NET matches found for '{role}'.** "
        "Please confirm the intended occupation below (or choose custom analysis):"
        if needs_confirmation
        else f"**Strong O*NET match found for '{role}'.** Confirm below or adjust if needed:"
    )
    lines = [header]
    for cand in candidates:
        desc = cand.get("description") or cand.get("explanation") or ""
        distinction = cand.get("distinction") or ""
        alias = cand.get("matched_alias") or ""
        basis = f"{cand.get('match_type', 'Match')} via '{alias}' ({cand.get('similarity_score', 0.0):.3f})" if alias else f"{cand.get('match_type', 'Match')} ({cand.get('similarity_score', 0.0):.3f})"
        bullet = f"- **{cand['onet_title']} (`{cand['onet_code']}`)** — *{basis}*"
        if desc:
            bullet += f"\n  - *Work:* {desc}"
        if distinction and distinction != desc:
            bullet += f"\n  - *Distinguishing focus:* {distinction}"
        lines.append(bullet)
    return "\n".join(lines)


def find_occupations(job_role: str):
    """Step 1: Suggest top-3 matching O*NET occupations for user confirmation."""
    role = str(job_role or "").strip()
    if not role:
        return (
            gr.update(choices=[CUSTOM_OPTION], value=CUSTOM_OPTION, visible=True),
            "Please enter a job role first.",
            {},
        )

    pipeline = get_pipeline()
    resolution = pipeline.suggest_occupations(role)
    candidates = resolution.get("candidates", [])

    choices = [_format_candidate_choice(c) for c in candidates] + [CUSTOM_OPTION]
    needs_confirm = bool(resolution.get("needs_confirmation"))
    default_val = None if needs_confirm else (choices[0] if candidates else CUSTOM_OPTION)

    cand_map = {_format_candidate_choice(c): c for c in candidates}
    state_payload = {
        "source_role": role.casefold(),
        "raw_role": role,
        "candidates": cand_map,
    }
    status_msg = _format_candidate_explanations(
        role=role,
        candidates=candidates,
        needs_confirmation=bool(resolution.get("needs_confirmation")),
    )

    return (
        gr.update(choices=choices, value=default_val, visible=True),
        status_msg,
        state_payload,
    )


def on_role_change():
    """Invalidate stale candidate selection whenever the job role textbox changes."""
    return (
        gr.update(choices=[], value=None, visible=False),
        "",
        {},
    )


def run_analysis(
    job_role: str,
    job_description: str,
    current_skills: str,
    selected_candidate: str,
    candidate_state: dict,
    history: list[dict] | None,
):
    """Step 2: Run full analysis for confirmed occupation or custom role."""
    history = list(history or [])
    role = str(job_role or "").strip()
    if not role:
        return (
            history,
            pd.DataFrame(),
            pd.DataFrame(),
            json.dumps({"error": "Please enter a job role."}, indent=2),
            gr.update(),
            gr.update(),
            candidate_state or {},
        )

    pipeline = get_pipeline()
    state = candidate_state or {}
    source_role = str(state.get("source_role", "")).strip()
    cand_map = state.get("candidates", {})

    # Reject stale candidate state if the user edited the job role without re-matching
    if source_role and source_role != role.casefold():
        return (
            history,
            pd.DataFrame(),
            pd.DataFrame(),
            json.dumps(
                {
                    "status": "stale_selection_rejected",
                    "message": (
                        f"Job role changed from '{state.get('raw_role', '')}' to '{role}'. "
                        "Please click 'Find Matching O*NET Occupations' again before analyzing."
                    ),
                },
                indent=2,
            ),
            gr.update(choices=[], value=None, visible=False),
            f"Role changed to '{role}'. Please click **Find Matching O*NET Occupations** to refresh candidates.",
            {},
        )

    cand = cand_map.get(selected_candidate)
    force_custom = selected_candidate == CUSTOM_OPTION

    # If user clicked Analyze directly without confirming an ambiguous match, pause and ask!
    if not cand and not force_custom:
        resolution = pipeline.suggest_occupations(role)
        if resolution.get("needs_confirmation") and resolution.get("candidates"):
            candidates = resolution["candidates"]
            choices = [_format_candidate_choice(c) for c in candidates] + [CUSTOM_OPTION]
            new_map = {_format_candidate_choice(c): c for c in candidates}
            new_state = {
                "source_role": role.casefold(),
                "raw_role": role,
                "candidates": new_map,
            }
            return (
                history,
                pd.DataFrame(),
                pd.DataFrame(),
                json.dumps(
                    {
                        "status": "confirmation_required",
                        "message": "Multiple O*NET matches found; please confirm one and click Analyze Job again.",
                        "candidates": candidates,
                    },
                    indent=2,
                ),
                gr.update(choices=choices, value=None, visible=True),
                _format_candidate_explanations(
                    role=role,
                    candidates=candidates,
                    needs_confirmation=True,
                ) + "\n\nClick **Analyze Job** again after confirming.",
                new_state,
            )

    try:
        result = pipeline.analyze(
            job_role=role,
            job_description=job_description,
            current_skills=current_skills,
            confirmed_onet_code=cand["onet_code"] if cand else None,
            confirmed_onet_title=cand["onet_title"] if cand else None,
            force_custom=force_custom and cand is None,
        )
    except Exception as exc:
        logger.error("Analysis failed cleanly: %s", type(exc).__name__)
        return (
            history,
            pd.DataFrame(),
            pd.DataFrame(),
            json.dumps({"status": "error", "error_type": type(exc).__name__}, indent=2),
            gr.update(),
            "An internal error occurred while analyzing this role. Please try again.",
            state,
        )

    user_msg = f"Analyze the job role: {role}"
    if cand:
        user_msg += f"\nConfirmed O*NET occupation: {cand['onet_title']} ({cand['onet_code']})"
    elif force_custom:
        user_msg += "\nMode: Custom occupation"
    if str(job_description or "").strip():
        user_msg += f"\n\nJob description:\n{job_description.strip()}"
    if str(current_skills or "").strip():
        user_msg += f"\n\nMy current skills:\n{current_skills.strip()}"

    history.append({"role": "user", "content": user_msg})
    history.append({"role": "assistant", "content": result.report_html})

    task_cols = [
        c
        for c in [
            "Exposure_Rank",
            "Task",
            "Exposure_Score",
            "Automation_Potential",
            "Human_Dependency",
            "Classification",
            "Importance",
            "Signal_Status",
        ]
        if c in result.analysis_df.columns
    ]
    task_table = result.analysis_df[task_cols] if not result.analysis_df.empty else pd.DataFrame()

    return (
        history,
        task_table,
        result.skills_df,
        json.dumps(result.metadata, indent=2),
        gr.update(),
        gr.update(),
        state,
    )


def clear_all():
    return (
        [],
        "",
        "",
        "",
        gr.update(choices=[], value=None, visible=False),
        "",
        {},
        pd.DataFrame(),
        pd.DataFrame(),
        "",
    )


def build_demo() -> gr.Blocks:
    """Construct the Gradio interface."""
    with gr.Blocks(title="AI Job Evolution Analyzer") as demo:
        candidate_state = gr.State({})

        gr.Markdown(
            """
# 🤖 AI Job Evolution Analyzer

### Assess AI exposure • Identify skill gaps • Discover learning resources • Explore career paths

Enter **any job role** (e.g., `Plumber`, `Teacher`, `Graphic Designer`, `Civil Engineer`, `Chef`, `Data Analyst`, `Nurse`).
"""
        )

        with gr.Row():
            with gr.Column(scale=1):
                job_role_input = gr.Textbox(
                    label="1. Job Role",
                    placeholder="e.g. Plumber, Teacher, Graphic Designer, Data Analyst",
                    lines=1,
                )
                find_btn = gr.Button("🔎 Find Matching O*NET Occupations")
                match_status = gr.Markdown("")
                candidate_radio = gr.Radio(
                    label="2. Confirm O*NET Occupation (or Custom)",
                    choices=[],
                    visible=False,
                )
                job_description_input = gr.Textbox(
                    label="Job Description (Optional)",
                    placeholder="Paste a job description for more specific analysis...",
                    lines=4,
                )
                skills_input = gr.Textbox(
                    label="Your Current Skills (Optional — comma-separated)",
                    placeholder="e.g. Excel, SQL, Python, Power BI, Statistics, Data Visualization",
                    lines=3,
                )
                with gr.Row():
                    analyze_btn = gr.Button("🔍 Analyze Job", variant="primary")
                    clear_btn = gr.Button("🗑 Clear")

                metadata_output = gr.Textbox(label="Agent Metadata", lines=10)

            with gr.Column(scale=2):
                with gr.Tabs():
                    with gr.Tab("Analysis Report"):
                        chatbot = gr.Chatbot(label="AI Agent", height=650)
                    with gr.Tab("Task Breakdown Table"):
                        task_df_out = gr.Dataframe(label="Task-Level Exposure")
                    with gr.Tab("Skill-Gap Table"):
                        skill_df_out = gr.Dataframe(label="Skill-Gap Analysis")

        find_btn.click(
            fn=find_occupations,
            inputs=[job_role_input],
            outputs=[candidate_radio, match_status, candidate_state],
        )

        job_role_input.submit(
            fn=find_occupations,
            inputs=[job_role_input],
            outputs=[candidate_radio, match_status, candidate_state],
        )

        job_role_input.change(
            fn=on_role_change,
            inputs=[],
            outputs=[candidate_radio, match_status, candidate_state],
        )

        analyze_btn.click(
            fn=run_analysis,
            inputs=[
                job_role_input,
                job_description_input,
                skills_input,
                candidate_radio,
                candidate_state,
                chatbot,
            ],
            outputs=[
                chatbot,
                task_df_out,
                skill_df_out,
                metadata_output,
                candidate_radio,
                match_status,
                candidate_state,
            ],
        )

        clear_btn.click(
            fn=clear_all,
            inputs=[],
            outputs=[
                chatbot,
                job_role_input,
                job_description_input,
                skills_input,
                candidate_radio,
                match_status,
                candidate_state,
                task_df_out,
                skill_df_out,
                metadata_output,
            ],
        )

    return demo


if __name__ == "__main__":
    settings = get_settings()
    app = build_demo()
    app.launch(
        server_name=settings.gradio_server_name,
        server_port=settings.gradio_server_port,
        share=settings.gradio_share,
    )
