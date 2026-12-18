"""HTML report formatting preserving the original Gradio visual identity."""

from __future__ import annotations

import html
from typing import Any

import pandas as pd

from .task_analysis import get_fallback_tier_summary


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value))


def create_report(
    role: str,
    resolution: dict[str, Any],
    task_source: str,
    analysis_df: pd.DataFrame,
    overall_score: float | None,
    skills_df: pd.DataFrame,
    careers_df: pd.DataFrame,
    resources: list[dict[str, Any]],
    user_skills: str,
    coverage_notes: list[str] | None = None,
    evidence_summary: dict[str, Any] | None = None,
) -> str:
    """Format the consolidated HTML analysis report for the Gradio Chatbot."""
    matched_title = resolution.get("onet_title") or role
    onet_code = resolution.get("onet_code")
    match_status = resolution.get("status", "generic")

    ev = evidence_summary or {}
    if ev.get("insufficient_custom_input"):
        msg = str(
            ev.get("insufficient_message")
            or "We couldn't identify this occupation in O*NET. Please provide a meaningful job description and actual day-to-day tasks to analyse a custom occupation."
        )
        return f"""
<div style="font-family: Arial, sans-serif; line-height: 1.55; max-width: 1100px;">
<h1>🤖 AI Job Evolution Analyzer</h1>
<h2>{esc(role)}</h2>
<p><b>Analysis status:</b> Unavailable (Insufficient occupational information)</p>
<hr>
<div class="evidence-integrity-panel" style="background: #1e293b; background-color: #1e293b; color: #e2e8f0; border: 1px solid #334155; border-left: 4px solid #f59e0b; border-radius: 6px; padding: 12px 16px; margin: 12px 0;">
<b style="color: #fbbf24;">Insufficient occupational information:</b><br>
{esc(msg)}
</div>
<p>No overall numerical score, template tasks, inferred skills, learning recommendations, or career recommendations were generated.</p>
</div>
"""

    if match_status in {"matched", "ambiguous"} and onet_code:
        reference_html = (
            f"<p><b>O*NET reference occupation:</b> {esc(matched_title)} ({esc(onet_code)})</p>"
        )
    else:
        reference_html = (
            "<p><b>Analysis basis:</b> Custom / non-O*NET occupational analysis</p>"
        )

    if overall_score is None:
        score_display = "Unavailable (Insufficient evidence)"
        interpretation = (
            "No tasks had complete, valid exposure signals (T, M, J), so an occupation-level "
            "AI exposure score could not be computed."
        )
    elif overall_score >= 70:
        score_display = f"{overall_score:.2f}/100"
        interpretation = (
            "Higher task-level AI exposure. Several activities have substantial "
            "current or emerging automation capability."
        )
    elif overall_score >= 45:
        score_display = f"{overall_score:.2f}/100"
        interpretation = (
            "Moderate task-level AI exposure. AI is likely to transform some activities "
            "while human involvement remains important."
        )
    else:
        score_display = f"{overall_score:.2f}/100"
        interpretation = (
            "Lower task-level AI exposure. Many activities continue to rely strongly "
            "on human judgment, physical work, or context."
        )

    task_rows = []
    used_fallback_signals = False
    total_tasks = len(analysis_df)
    included_tasks = 0
    supplemented_tasks = 0
    for _, row in analysis_df.iterrows():
        full_task = str(row["Task"])
        rank_val = row.get("Exposure_Rank")
        rank_str = str(int(rank_val)) if pd.notna(rank_val) else "—"
        exp_val = row.get("Exposure_Score")
        is_included = pd.notna(exp_val)
        if is_included:
            included_tasks += 1
        exp_str = f"{float(exp_val):.1f}" if is_included else "Unavailable"
        auto_val = row.get("Automation_Potential")
        auto_str = f"{float(auto_val):.1f}/5" if pd.notna(auto_val) else "—"
        hum_val = row.get("Human_Dependency")
        hum_str = f"{float(hum_val):.1f}/5" if pd.notna(hum_val) else "—"
        sig_status = str(row.get("Signal_Status", "")).strip()
        if sig_status == "Fallback":
            used_fallback_signals = True
        task_prov = str(row.get("Task_Provenance", "")).strip() or (
            "O*NET Official Task" if task_source == "O*NET" else str(task_source)
        )
        if "Supplementary" in task_prov or "Template" in task_prov:
            supplemented_tasks += 1
        cls_prov = str(row.get("Classification_Provenance", "")).strip() or (
            "LLM-Assisted Classification"
            if sig_status == "LLM"
            else ("Offline Heuristic Classification" if sig_status == "Fallback" else "Insufficient evidence")
        )
        ev_dims = str(row.get("Evidence_Dimensions", "")).strip()
        incl_label = "Included" if is_included else "Excluded"
        prov_cell = f"{task_prov} | {cls_prov} ({incl_label})"
        if ev_dims and ev_dims != "none":
            prov_cell += f" [Dims: {ev_dims}]"
        rationale = str(row.get("rationale", "")).strip() or str(row.get("Score_Status", "")).strip()
        task_rows.append(
            f"<tr>"
            f"<td>{rank_str}</td>"
            f"<td>{esc(full_task)}</td>"
            f"<td>{exp_str}</td>"
            f"<td>{auto_str}</td>"
            f"<td>{hum_str}</td>"
            f"<td>{esc(row['Classification'])}</td>"
            f"<td><small>{esc(prov_cell)}</small></td>"
            f"<td><small>{esc(rationale)}</small></td>"
            f"</tr>"
        )

    excluded_tasks = max(0, total_tasks - included_tasks)
    ev = evidence_summary or {}
    cls_cov = ev.get("classification_coverage") or {
        "total_tasks": total_tasks,
        "tasks_included": included_tasks,
        "tasks_excluded": excluded_tasks,
        "pct_included": round(100.0 * included_tasks / total_tasks, 1) if total_tasks else 0.0,
        "pct_excluded": round(100.0 * excluded_tasks / total_tasks, 1) if total_tasks else 0.0,
    }
    rat_cov = ev.get("onet_rating_coverage")
    if not rat_cov:
        official_tot = total_tasks if task_source == "O*NET" else 0
        official_rat = (
            int(
                (
                    analysis_df["Ratings_Source"].astype(str).eq("O*NET task_ratings.csv")
                    & pd.to_numeric(analysis_df.get("Importance"), errors="coerce").notna()
                ).sum()
            )
            if (official_tot > 0 and "Ratings_Source" in analysis_df.columns)
            else 0
        )
        rat_cov = {
            "official_tasks_total": official_tot,
            "official_tasks_rated": official_rat,
            "pct_official_rated": round(100.0 * official_rat / official_tot, 1) if official_tot else 0.0,
            "weighting_basis": (
                "O*NET Importance-weighted"
                if official_rat > 0
                else ("Equal-weight fallback (missing O*NET ratings)" if official_tot > 0 else "Equal-weight (supplementary/template tasks)")
            ),
            "source_completeness_status": (
                "no_official_tasks"
                if official_tot == 0
                else ("official_tasks_and_ratings_present" if official_rat == official_tot else "partial_or_missing_ratings")
            ),
        }
    prov_cov = ev.get("task_provenance_summary") or {
        "official_onet_tasks": total_tasks - supplemented_tasks,
        "pct_official": round(100.0 * (total_tasks - supplemented_tasks) / total_tasks, 1) if total_tasks else 0.0,
        "ai_supplementary_tasks": supplemented_tasks if "AI-Generated" in str(task_source) else 0,
        "pct_ai_supplementary": round(100.0 * supplemented_tasks / total_tasks, 1) if (total_tasks and "AI-Generated" in str(task_source)) else 0.0,
        "offline_template_tasks": supplemented_tasks if "AI-Generated" not in str(task_source) else 0,
        "pct_offline_template": round(100.0 * supplemented_tasks / total_tasks, 1) if (total_tasks and "AI-Generated" not in str(task_source)) else 0.0,
    }
    score_bd = ev.get("score_breakdown") or {}
    rag_use = ev.get("rag_usage") or {}

    comp = score_bd.get("score_composition", "official_only" if prov_cov["official_onet_tasks"] > 0 and supplemented_tasks == 0 else "supplementary_only")
    if comp == "blended":
        off_s = score_bd.get("official_only_score")
        off_disp = f"{off_s:.2f}/100" if off_s is not None else "Unavailable"
        score_basis_line = f"Blended estimate (Official-only score: {off_disp}; weighting: {score_bd.get('weighting_basis', rat_cov['weighting_basis'])})"
    elif comp == "user_supplied_only":
        score_basis_line = "User-supplied tasks (deterministic task-based estimate; equal-weight)"
    elif comp == "supplementary_only":
        score_basis_line = "Supplementary/template estimate (no official O*NET tasks; equal-weight)"
    elif comp == "unavailable":
        score_basis_line = "Unavailable (no tasks with valid exposure signals)"
    else:
        score_basis_line = f"Official O*NET tasks only ({rat_cov.get('weighting_basis', 'O*NET Importance-weighted')})"

    warnings_list: list[str] = []
    if cls_cov["tasks_excluded"] > 0:
        warnings_list.append(f"{cls_cov['tasks_excluded']}/{cls_cov['total_tasks']} tasks excluded due to insufficient classifier evidence.")
    if rat_cov["official_tasks_total"] > 0 and rat_cov["official_tasks_rated"] < rat_cov["official_tasks_total"]:
        warnings_list.append(
            f"Equal-weight fallback used where O*NET Importance ratings are missing "
            f"({rat_cov['official_tasks_rated']}/{rat_cov['official_tasks_total']} official tasks rated)."
        )
    if prov_cov["ai_supplementary_tasks"] > 0 or prov_cov["offline_template_tasks"] > 0:
        warnings_list.append("Includes non-O*NET supplementary/template tasks requiring validation.")

    rag_line = ""
    if rag_use:
        rag_line = (
            f"<br><b>RAG context:</b> {rag_use.get('rag_docs_retrieved', 0)} doc(s) retrieved "
            f"(mode: {esc(rag_use.get('rag_mode', 'unavailable'))}; "
            f"used in classification: {'Yes' if rag_use.get('rag_used_for_classification') else 'No'}; "
            f"used in supplementation: {'Yes' if rag_use.get('rag_used_for_supplementation') else 'No'}). "
            f"<i>RAG retrieval does not establish O*NET source completeness.</i>"
        )

    warn_html = (
        "<br><b>Coverage notice:</b> " + " ".join(esc(w) for w in warnings_list)
        if warnings_list
        else ""
    )
    user_supp_count = prov_cov.get("user_supplied_tasks", 0)
    user_supp_pct = prov_cov.get("pct_user_supplied", 0.0)
    prov_summary_line = (
        f'{prov_cov["official_onet_tasks"]} Official O*NET ({prov_cov["pct_official"]:.1f}%), '
        f'{prov_cov["ai_supplementary_tasks"]} AI-Generated Supplementary ({prov_cov["pct_ai_supplementary"]:.1f}%), '
        f'{prov_cov["offline_template_tasks"]} Offline Template ({prov_cov["pct_offline_template"]:.1f}%)'
    )
    if user_supp_count > 0:
        prov_summary_line += f', {user_supp_count} User-Supplied ({user_supp_pct:.1f}%)'
    prov_summary_line += "."

    coverage_banner_html = (
        f'<div class="evidence-integrity-panel" style="background: #1e293b; background-color: #1e293b; color: #e2e8f0; '
        f'border: 1px solid #334155; border-left: 4px solid #60a5fa; border-radius: 6px; '
        f'padding: 10px 14px; margin: 10px 0; font-size: 0.92em; line-height: 1.55;">'
        f'<b style="color: #f8fafc;">Evidence &amp; Score Integrity:</b><br>'
        f'<b style="color: #f8fafc;">Score composition:</b> {esc(score_basis_line)}<br>'
        f'<b style="color: #f8fafc;">Classification coverage:</b> {cls_cov["tasks_included"]}/{cls_cov["total_tasks"]} tasks scored ({cls_cov["pct_included"]:.1f}%) '
        f'<i style="color: #cbd5e1;">(measures classifier scoring inclusion, not O*NET source completeness)</i>.<br>'
        f'<b style="color: #f8fafc;">O*NET rating coverage:</b> {rat_cov["official_tasks_rated"]}/{rat_cov["official_tasks_total"]} official O*NET tasks have Importance ratings ({rat_cov["pct_official_rated"]:.1f}%).<br>'
        f'<b style="color: #f8fafc;">Source completeness:</b> Completeness of O*NET task statements beyond the records available in this dataset cannot be independently established.<br>'
        f'<b style="color: #f8fafc;">Task provenance:</b> {prov_summary_line}'
        f"{rag_line}"
        f"{warn_html}"
        f"</div>"
    )

    ml_exp = ev.get("ml_exposure")
    score_source = ev.get("score_source")
    task_based_score = ev.get("task_based_score")
    fallback_reason = ev.get("fallback_reason")
    if score_source is None:
        if isinstance(ml_exp, dict) and ml_exp.get("available") and ml_exp.get("score") is not None:
            score_source = "ml_model"
        else:
            score_source = "task_based_fallback"

    if score_source == "ml_model" and isinstance(ml_exp, dict) and ml_exp.get("score") is not None:
        ml_score = float(ml_exp["score"])
        ml_model_name = esc(ml_exp.get("model_name", "ridge"))
        ml_scope = esc(ml_exp.get("scope", "US O*NET 31.0 occupation data"))
        ml_basis_note = (
            "Model estimate based on the matched O*NET occupation."
            if onet_code
            else "Model estimate based on custom occupational text."
        )
        task_ref_val = task_based_score if task_based_score is not None else ev.get("score_breakdown", {}).get("official_only_score")
        task_ref_str = f"{float(task_ref_val):.2f}/100" if task_ref_val is not None else "Unavailable"
        caution_html = ""
        if task_ref_val is not None and abs(ml_score - float(task_ref_val)) >= 15.0:
            diff_pts = abs(ml_score - float(task_ref_val))
            caution_html = (
                f'<br><b style="color: #fbbf24;">Score divergence caution:</b> '
                f'The ML occupation-level estimate ({ml_score:.2f}/100) and the deterministic task-level score '
                f'({float(task_ref_val):.2f}/100) differ substantially ({diff_pts:.2f} points). '
                f'They measure different signals (research-labeled occupation exposure vs. task-by-task rubric aggregation), '
                f'and neither is automatically correct on its own.'
            )
        sim_diag_html = ""
        ood_sim = ml_exp.get("ood_max_similarity")
        if ood_sim is not None and float(ood_sim) < 0.6228:
            sim_diag_html = (
                f'<br><i style="color: #cbd5e1;">Similarity diagnostic: max cosine similarity '
                f'({float(ood_sim):.3f}) to training occupations is below the training-fold 10th percentile (0.623); '
                f'this is an informational similarity diagnostic, not calibrated confidence.</i>'
            )
        ml_exposure_html = (
            f'<div class="ml-exposure-panel" style="background: #1e293b; background-color: #1e293b; color: #e2e8f0; '
            f'border: 1px solid #334155; border-left: 4px solid #38bdf8; border-radius: 6px; '
            f'padding: 10px 14px; margin: 10px 0; font-size: 0.92em; line-height: 1.55;">'
            f'<b style="color: #f8fafc;">Overall exposure: model estimate for the occupation</b> '
            f'(<code>ml_model</code>, {ml_model_name})<br>'
            f'<b style="color: #f8fafc;">Model source:</b> Eloundou et al. (2023) | '
            f'<b style="color: #f8fafc;">Target:</b> human_rating_beta = E1 + 0.5 &times; E2 | '
            f'<b style="color: #f8fafc;">Scope:</b> {ml_scope}<br>'
            f'<b style="color: #f8fafc;">Task breakdown: engine analysis</b> '
            f'(deterministic weighted task score: <b>{esc(task_ref_str)}</b>)<br>'
            f'<i style="color: #cbd5e1;">{esc(ml_basis_note)} This is an exposure estimate, not a prediction of job loss.</i>'
            f'{sim_diag_html}'
            f'{caution_html}'
            f'</div>'
        )
    else:
        unavail_reason = (
            str(fallback_reason)
            if fallback_reason
            else (
                str(ml_exp.get("reason") or "ML model unavailable")
                if isinstance(ml_exp, dict)
                else "ML model not run"
            )
        )
        ml_exposure_html = (
            f'<div class="ml-exposure-panel" style="background: #1e293b; background-color: #1e293b; color: #e2e8f0; '
            f'border: 1px solid #334155; border-left: 4px solid #64748b; border-radius: 6px; '
            f'padding: 10px 14px; margin: 10px 0; font-size: 0.92em; line-height: 1.55;">'
            f'<b style="color: #f8fafc;">Overall exposure: deterministic task-based fallback</b> '
            f'(<code>task_based_fallback</code> | Task breakdown: engine analysis)<br>'
            f'<b style="color: #f8fafc;">Fallback reason:</b> {esc(unavail_reason)}<br>'
            f'<b style="color: #f8fafc;">ML reference:</b> Eloundou et al. (2023), '
            f'Target: human_rating_beta = E1 + 0.5 &times; E2, Scope: US O*NET 31.0 occupation data (not used for headline score).<br>'
            f'<i style="color: #cbd5e1;">This is an exposure estimate, not a prediction of job loss.</i>'
            f'</div>'
        )

    task_note_html = ""
    if used_fallback_signals:
        tiers_text = get_fallback_tier_summary()
        task_note_html = (
            f"<p><small><b>Scoring note:</b> Tasks were evaluated with the offline keyword-rubric "
            f"fallback ({esc(tiers_text)} tiers) because no LLM API key is configured. "
            f"Tasks falling into the same rubric tier receive identical ratings; tasks with no "
            f"recognized evidence cues are marked <i>Insufficient evidence</i> rather than assigned a moderate score.</small></p>"
        )

    def _format_skill_row(r: pd.Series) -> str:
        return (
            f"<tr><td>{esc(r['Skill'])}</td><td>{esc(r.get('Category', 'Core & Transferable Competencies'))}</td>"
            f"<td>{esc(r.get('Priority', 'Unclassified'))}</td>"
            f"<td><b>{esc(r['Status'])}</b></td>"
            f"<td>{float(r.get('Similarity', 0.0)):.3f}</td><td>{esc(r['Reason'])}</td></tr>"
        )

    primary_df = skills_df.head(10)
    extra_df = skills_df.iloc[10:]

    category_sections = [
        ("Technical Skills & Software (O*NET software_skills.csv)", "Technical Skills & Software"),
        ("Knowledge Areas (O*NET Knowledge 31.0)", "Knowledge Areas"),
        ("Core & Transferable Competencies (O*NET Skills 30.1)", "Core & Transferable Competencies"),
        ("Inferred Competencies (Task-Derived, Not O*NET Rated)", "Inferred Competency"),
    ]
    grouped_tables_html = []
    matched_cat_values = set()
    for heading, cat_val in category_sections:
        matched_cat_values.add(cat_val)
        sub = primary_df[primary_df["Category"] == cat_val] if not primary_df.empty else pd.DataFrame()
        if not sub.empty:
            rows_html = "".join(_format_skill_row(r) for _, r in sub.iterrows())
            grouped_tables_html.append(
                f"<h4>{esc(heading)}</h4>"
                f'<table border="1" cellpadding="8" cellspacing="0" style="border-collapse: collapse; width:100%; margin-bottom: 10px;">'
                f"<thead><tr><th>Skill</th><th>Category</th><th>Priority</th><th>Status</th><th>Similarity</th><th>Basis</th></tr></thead>"
                f"<tbody>{rows_html}</tbody></table>"
            )
    if not primary_df.empty:
        other_sub = primary_df[~primary_df["Category"].isin(matched_cat_values)]
        if not other_sub.empty:
            rows_html = "".join(_format_skill_row(r) for _, r in other_sub.iterrows())
            grouped_tables_html.append(
                f'<table border="1" cellpadding="8" cellspacing="0" style="border-collapse: collapse; width:100%; margin-bottom: 10px;">'
                f"<thead><tr><th>Skill</th><th>Category</th><th>Priority</th><th>Status</th><th>Similarity</th><th>Basis</th></tr></thead>"
                f"<tbody>{rows_html}</tbody></table>"
            )
    primary_skills_html = "".join(grouped_tables_html) if grouped_tables_html else "<p>No skill records available.</p>"

    extra_skill_rows = [_format_skill_row(r) for _, r in extra_df.iterrows()]
    extra_skills_html = ""
    if extra_skill_rows:
        extra_skills_html = (
            f'<details style="margin-top: 8px;">'
            f'<summary style="cursor: pointer; font-weight: bold;">'
            f'Show all {len(skills_df)} skills from full occupation catalogue '
            f'(+{len(extra_skill_rows)} additional matched/related items)</summary>'
            f'<table border="1" cellpadding="8" cellspacing="0" '
            f'style="border-collapse: collapse; width:100%; margin-top: 6px;">'
            f'<thead><tr><th>Skill</th><th>Category</th><th>Priority</th>'
            f'<th>Status</th><th>Similarity</th><th>Basis</th></tr></thead>'
            f'<tbody>{"".join(extra_skill_rows)}</tbody></table></details>'
        )

    if not user_skills.strip():
        skill_intro = (
            "<p><b>Your current skills:</b> Not provided. "
            "<i>A personalized skill-gap assessment cannot yet be completed; "
            "displaying the occupation skill profile (status: <b>Not provided</b>). "
            "Enter your current skills and rerun to see Have / Partial / Missing gaps.</i></p>"
        )
    else:
        have_cnt = int((skills_df["Status"] == "Have").sum()) if not skills_df.empty else 0
        partial_cnt = int((skills_df["Status"] == "Partial").sum()) if not skills_df.empty else 0
        missing_cnt = int((skills_df["Status"] == "Missing").sum()) if not skills_df.empty else 0
        skill_intro = (
            f"<p><b>Your current skills:</b> {esc(user_skills)}<br>"
            f"<small><b>Match summary:</b> {have_cnt} Have | {partial_cnt} Partial | {missing_cnt} Missing "
            f"(<i>Have</i> = strong match, <i>Partial</i> = related/incomplete, <i>Missing</i> = not found in supplied skills).</small></p>"
        )

    career_rows = [
        f"<tr><td><b>{esc(r['Career'])}</b></td>"
        f"<td>{esc(r.get('Target_Code', 'N/A'))}</td>"
        f"<td>{esc(r['Reason'])}</td></tr>"
        for _, r in careers_df.iterrows()
    ]

    if career_rows:
        careers_html = (
            '<table border="1" cellpadding="8" cellspacing="0" style="border-collapse: collapse; width:100%;">'
            "<thead><tr><th>Career</th><th>O*NET Code</th><th>Similarity &amp; Basis</th></tr></thead>"
            f'<tbody>{"".join(career_rows)}</tbody></table>'
        )
    else:
        careers_html = (
            "<p>Relevant related career matches could not be established from available similarity evidence.</p>"
        )

    is_suggested_profile = bool(
        resources and resources[0].get("mode") == "suggested_profile"
    )
    resources_heading = (
        "🎓 Suggested Learning Areas (No Current Skills Supplied)"
        if is_suggested_profile
        else "🎓 Skill-Gap Learning Resources"
    )
    if resources:
        grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for res in resources:
            grouped.setdefault((res["skill"], res["status"]), []).append(res)
        res_parts = [
            "<p><small><i>Note: Provider entries marked '(Search link)' open targeted role+skill searches rather than pre-verified courses.</i></small></p>"
        ]
        for (skill, status), items in grouped.items():
            why_text = items[0].get("why_it_matters", "") if items else ""
            res_parts.append(f"<h4>{esc(skill)} <small>({esc(status)})</small></h4>")
            if why_text:
                res_parts.append(f"<p><small><b>Why it matters:</b> {esc(why_text)}</small></p>")
            res_parts.append("<ul>")
            for item in items:
                res_parts.append(
                    f'<li><a href="{esc(item["url"])}" target="_blank" rel="noopener noreferrer">'
                    f'{esc(item["title"])}</a> <small>— {esc(item["provider"])}</small>'
                    f'<br><span>{esc(item["description"])}</span></li>'
                )
            res_parts.append("</ul>")
        resources_html = "".join(res_parts)
    else:
        resources_html = (
            "<p>No missing or partial skill gaps were identified, "
            "so additional learning resources are not required.</p>"
        )

    notes_html = ""
    if coverage_notes:
        notes_html = "<p><small><b>Coverage note:</b> " + " ".join(
            esc(n) for n in coverage_notes
        ) + "</small></p>"

    return f"""
<div style="font-family: Arial, sans-serif; line-height: 1.55; max-width: 1100px;">
<h1>🤖 AI Job Evolution Analyzer</h1>
<h2>{esc(role)}</h2>
{reference_html}
<hr>
<h2>📊 Job-Level AI Exposure</h2>
<div style="font-size: 34px; font-weight: bold; margin: 10px 0;">{esc(score_display)}</div>
<p>{esc(interpretation)}</p>
{coverage_banner_html}
{ml_exposure_html}
<p><b>Important:</b> Exposure Score (0–100) reflects task-level AI exposure; Automation Potential (1–5) reflects tool capability; Human Dependency (1–5) reflects required human judgment. This is not a prediction of full job replacement.</p>
<hr>
<h2>🔍 Task Analysis</h2>
<p><small><b>Task breakdown: engine analysis</b></small></p>
<table border="1" cellpadding="8" cellspacing="0" style="border-collapse: collapse; width:100%;">
<thead><tr><th>Rank</th><th>Task</th><th>Exposure (0–100)</th><th>Automation</th><th>Human Dep.</th><th>Classification</th><th>Provenance &amp; Dimensions</th><th>Evidence / Basis</th></tr></thead>
<tbody>{"".join(task_rows)}</tbody>
</table>
<p><b>Task source:</b> {esc(task_source)}</p>
{task_note_html}
<hr>
<h2>🧠 Skill-Gap Analysis</h2>
{skill_intro}
{primary_skills_html}
{extra_skills_html}
{notes_html}
<hr>
<h2>{esc(resources_heading)}</h2>
{resources_html}
<hr>
<h2>🚀 Related Career Paths</h2>
<p><small><i>Similarity-based suggestions from O*NET occupation profiles (not guaranteed career transitions).</i></small></p>
{careers_html}
<hr>
<h3>ℹ️ Analysis Information</h3>
<p><b>Role entered:</b> {esc(role)} | <b>Confirmed O*NET match:</b> {esc(matched_title)} | <b>O*NET code:</b> {esc(onet_code or "Custom")}</p>
</div>
"""
