"""O*NET-grounded skill intelligence, full-catalogue matching, and evidence-based priority classification."""

from __future__ import annotations

import json
import re
from typing import Any

import numpy as np
import pandas as pd

from .data_loader import ONETDatasets, normalize_text
from .llm_client import LLMClient
from .validation import SkillListResponse

# General-purpose office productivity categories must not be marked Core for technical/domain roles.
_OFFICE_ELEMENT_NAMES = frozenset(
    {
        "electronic mail software",
        "word processing software",
        "office suite software",
        "presentation software",
        "spreadsheet software",
        "calendar and scheduling software",
        "video conferencing software",
        "instant messaging software",
    }
)

# Common technology/skill aliases so spelling variations don't produce false Missing gaps.
_SKILL_ALIASES: dict[str, str] = {
    "sql": "structured query language",
    "structured query language": "sql",
    "aws": "amazon web services",
    "amazon web services": "aws",
    "gcp": "google cloud platform",
    "k8s": "kubernetes",
    "ml": "machine learning",
    "ai": "artificial intelligence",
    "bi": "business intelligence",
    "js": "javascript",
    "ts": "typescript",
    "postgres": "postgresql",
    "cad": "computer aided design",
    "ms excel": "microsoft excel",
    "excel": "microsoft excel",
    "powerbi": "microsoft power bi",
    "power bi": "microsoft power bi",
}


def _expand_skill_variants(skill_text: str) -> list[str]:
    """Return normalized skill text plus context-preserving alias variants for matching."""
    norm = normalize_text(skill_text)
    if not norm:
        return []
    variants = [norm]
    norm_tokens = norm.split()
    for short, full in _SKILL_ALIASES.items():
        if norm == short:
            variants.append(full)
        elif short in norm_tokens and full not in norm:
            # Replace only the alias token in-place so surrounding product/vendor context is preserved.
            replaced = " ".join(full if tok == short else tok for tok in norm_tokens)
            variants.append(replaced)
    return list(dict.fromkeys(v.strip() for v in variants if v.strip()))


def parse_user_skills(user_skills_text: str) -> list[str]:
    """Parse comma/semicolon/newline-separated user skills cleanly."""
    if not user_skills_text or not str(user_skills_text).strip():
        return []
    raw_items = re.split(r"[,;\n]+", str(user_skills_text))
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in raw_items:
        s = item.strip()
        norm = normalize_text(s)
        if s and norm and norm not in seen:
            seen.add(norm)
            cleaned.append(s)
    return cleaned


def _build_occupation_corroboration_text(
    datasets: ONETDatasets,
    onet_code: str,
    task_df: pd.DataFrame | None = None,
) -> str:
    """Build combined occupation description + all O*NET task statements to corroborate tools."""
    parts: list[str] = []
    if not datasets.occupation_data.empty:
        occ = datasets.occupation_data[
            datasets.occupation_data["O*NET-SOC Code"].astype(str) == str(onet_code)
        ]
        if not occ.empty:
            parts.append(str(occ.iloc[0].get("Title", "")))
            parts.append(str(occ.iloc[0].get("Description", "")))
    if not datasets.task_statements.empty:
        ts = datasets.task_statements[
            datasets.task_statements["O*NET-SOC Code"].astype(str) == str(onet_code)
        ]
        if not ts.empty:
            parts.extend(str(t) for t in ts["Task"].tolist())
    if task_df is not None and not task_df.empty and "Task" in task_df.columns:
        parts.extend(str(t) for t in task_df["Task"].tolist())
    return normalize_text(" ".join(parts))


def _is_corroborated(tool_name: str, element_name: str, context_norm: str) -> bool:
    """Check if a tool or its O*NET element domain appears in the occupation's tasks/description."""
    if not context_norm:
        return False
    ctx_tokens = set(context_norm.split())
    for variant in _expand_skill_variants(tool_name):
        if len(variant) >= 3 and variant in context_norm:
            return True
    elem_tokens = {
        t
        for t in normalize_text(element_name).split()
        if len(t) >= 4 and t not in {"software", "system", "user", "interface", "tool", "tools"}
    }
    return bool(elem_tokens & ctx_tokens)


def extract_full_skill_catalogue(
    datasets: ONETDatasets,
    onet_code: str | None,
    task_df: pd.DataFrame | None = None,
) -> tuple[list[dict[str, str]], list[str]]:
    """
    Extract the COMPLETE O*NET skill catalogue for an occupation (not truncated to top-10).

    Each item includes:
        - skill: name
        - category: 'Core Competency' (O*NET Skills/Knowledge) or 'Technology Stack' (software_skills.csv)
        - priority: 'Core' | 'Important' | 'Optional' | 'Unclassified'
        - source: dataset provenance
    """
    records: list[dict[str, str]] = []
    seen: set[str] = set()
    notes: list[str] = []

    if not onet_code:
        return records, ["No O*NET occupation code; using role/task-derived skills (Unclassified priority)."]

    # 1. Official O*NET Skills (30.1) & Knowledge (31.0) — empirical IM scale (1-5)
    for label, category_name, df in [
        ("O*NET Skills (30.1)", "Core & Transferable Competencies", datasets.skills),
        ("O*NET Knowledge (31.0)", "Knowledge Areas", datasets.knowledge),
    ]:
        if df.empty:
            continue
        sub = df[df["O*NET-SOC Code"].astype(str) == str(onet_code)].copy()
        if sub.empty:
            continue
        if "Scale ID" in sub.columns:
            im_sub = sub[sub["Scale ID"].astype(str).str.upper() == "IM"].copy()
            if not im_sub.empty:
                sub = im_sub
        if "Recommend Suppress" in sub.columns:
            sub = sub[sub["Recommend Suppress"].astype(str).str.upper() != "Y"]
        sub["Data Value"] = pd.to_numeric(sub["Data Value"], errors="coerce")
        sub = sub.dropna(subset=["Data Value"]).sort_values("Data Value", ascending=False)

        for _, row in sub.iterrows():
            name = str(row.get("Element Name", "")).strip()
            val = float(row["Data Value"])
            norm = normalize_text(name)
            if not name or norm in seen:
                continue
            if val >= 3.75:
                priority = "Core"
            elif val >= 3.00:
                priority = "Important"
            elif val >= 2.00:
                priority = "Optional"
            else:
                priority = "Unclassified"
            seen.add(norm)
            records.append(
                {
                    "skill": name,
                    "category": category_name,
                    "priority": priority,
                    "source": f"{label} (IM={val:.2f})",
                }
            )

    if datasets.skills.empty or datasets.knowledge.empty:
        notes.append(
            "Official O*NET Skills/Knowledge tables are partially or fully absent in data/; "
            "coverage relies on available O*NET tables."
        )
    elif not any("O*NET Skills" in r["source"] for r in records) or not any(
        "O*NET Knowledge" in r["source"] for r in records
    ):
        notes.append(
            f"O*NET occupation {onet_code} lacks complete Skills (30.1) or Knowledge (31.0) "
            "ratings; remaining slots use software_skills.csv or unrated task-derived skills."
        )

    # 2. Complete O*NET software_skills.csv (31.0) — Technology Stack (never Core)
    if not datasets.software_skills.empty:
        sw = datasets.software_skills[
            datasets.software_skills["O*NET-SOC Code"].astype(str) == str(onet_code)
        ].copy()
        if not sw.empty:
            context_norm = _build_occupation_corroboration_text(datasets, onet_code, task_df)
            sw["__hot"] = sw["Hot Technology"].astype(str).str.upper().eq("Y").astype(int)
            sw["__demand"] = sw["In Demand"].astype(str).str.upper().eq("Y").astype(int)
            sw["__office"] = (
                sw["Element Name"]
                .astype(str)
                .map(normalize_text)
                .isin(_OFFICE_ELEMENT_NAMES)
                .astype(int)
            )
            sw["__corrob"] = [
                1
                if _is_corroborated(
                    str(r.get("Workplace Example", "")),
                    str(r.get("Element Name", "")),
                    context_norm,
                )
                else 0
                for _, r in sw.iterrows()
            ]
            sw["__score"] = (
                (1 - sw["__office"]) * 10
                + sw["__demand"] * 4
                + sw["__corrob"] * 3
                + sw["__hot"] * 1
            )
            sw = sw.sort_values(
                by=["__score", "Element Name", "Workplace Example"],
                ascending=[False, True, True],
            )

            for _, row in sw.iterrows():
                ex = str(row.get("Workplace Example", "")).strip()
                norm = normalize_text(ex)
                if not ex or norm in seen:
                    continue
                is_office = bool(row["__office"])
                is_demand = bool(row["__demand"])
                is_hot = bool(row["__hot"])
                is_corrob = bool(row["__corrob"])

                if is_office:
                    priority = "Important" if (is_demand and is_corrob) else "Optional"
                else:
                    if is_demand and is_corrob:
                        priority = "Important"
                    elif is_demand or (is_hot and is_corrob):
                        priority = "Optional"
                    else:
                        priority = "Unclassified"

                seen.add(norm)
                records.append(
                    {
                        "skill": ex,
                        "category": "Technical Skills & Software",
                        "priority": priority,
                        "source": "O*NET software_skills.csv (31.0)",
                    }
                )

    return records, notes


_BASELINE_LITERACY_SKILLS = frozenset(
    {
        "reading comprehension",
        "active listening",
        "speaking",
        "writing",
        "active learning",
    }
)


def select_display_skills(
    catalogue: list[dict[str, str]],
    max_skills: int = 10,
) -> list[dict[str, str]]:
    """Select a balanced compact display profile across technical software, knowledge, and competencies."""
    tech_part = [r for r in catalogue if r.get("category") == "Technical Skills & Software"]
    know_part = [r for r in catalogue if r.get("category") == "Knowledge Areas"]
    comp_all = [r for r in catalogue if r.get("category") == "Core & Transferable Competencies"]
    # Prefer analytical/domain O*NET Skills ahead of baseline communication items at similar ratings
    comp_domain = [r for r in comp_all if normalize_text(r["skill"]) not in _BASELINE_LITERACY_SKILLS]
    comp_base = [r for r in comp_all if normalize_text(r["skill"]) in _BASELINE_LITERACY_SKILLS]
    comp_part = comp_domain + comp_base
    inferred_part = [r for r in catalogue if r.get("category") == "Inferred Competency"]

    selected: list[dict[str, str]] = []
    if tech_part:
        selected.extend(tech_part[:4])
    selected.extend(know_part[:3])
    selected.extend(comp_part[:3])
    if not know_part and not comp_part and inferred_part:
        selected.extend(inferred_part[:4])

    # Fill any remaining slots up to max_skills
    seen = {normalize_text(r["skill"]) for r in selected}
    for pool in (tech_part[4:], know_part[3:], comp_part[3:], inferred_part):
        for r in pool:
            if len(selected) >= max_skills:
                break
            norm = normalize_text(r["skill"])
            if norm not in seen:
                selected.append(r)
                seen.add(norm)
    return selected[:max_skills]


def extract_onet_skills_for_occupation(
    datasets: ONETDatasets,
    onet_code: str | None,
    max_skills: int = 10,
    task_df: pd.DataFrame | None = None,
) -> tuple[list[dict[str, str]], list[str]]:
    """Return the compact display subset of the occupation's O*NET skill catalogue."""
    catalogue, notes = extract_full_skill_catalogue(datasets, onet_code, task_df)
    return select_display_skills(catalogue, max_skills=max_skills), notes


def _extract_deterministic_task_competencies(
    role: str,
    task_df: pd.DataFrame,
    limit: int = 4,
) -> list[str]:
    """Derive concise competency labels from task statements when O*NET Skills/Knowledge are absent."""
    theme_rules: list[tuple[tuple[str, ...], str]] = [
        (("financial", "investment", "portfolio", "valuation", "budget", "forecast"), "Financial analysis and forecasting"),
        (("risk", "compliance", "audit", "regulatory", "policy"), "Risk assessment and regulatory compliance"),
        (("data", "database", "statistical", "model", "quantitative", "metrics"), "Quantitative and data analysis"),
        (("report", "present", "recommend", "brief", "communicate", "client", "stakeholder"), "Stakeholder reporting and advisory"),
        (("software", "system", "code", "program", "automate", "algorithm"), "Software and technical implementation"),
        (("security", "threat", "vulnerability", "incident", "network"), "Security monitoring and risk mitigation"),
        (("patient", "clinical", "medical", "diagnos", "care", "treatment"), "Clinical care and patient assessment"),
        (("install", "repair", "inspect", "maintain", "equipment", "pipe"), "Technical installation and maintenance"),
    ]
    tasks_text = " ".join(
        str(t).lower() for t in (task_df["Task"].tolist() if not task_df.empty and "Task" in task_df.columns else [])
    )
    derived: list[str] = []
    if tasks_text:
        for keywords, label in theme_rules:
            if any(kw in tasks_text for kw in keywords):
                derived.append(label)
            if len(derived) >= limit:
                return derived[:limit]

    role_lower = role.strip().lower() or "role"
    fallback_templates = [
        f"Core {role_lower} domain knowledge",
        f"{role_lower.title()} tools and methods",
        "Problem solving and troubleshooting",
        "Documentation and recordkeeping",
    ]
    for item in fallback_templates:
        if item not in derived:
            derived.append(item)
        if len(derived) >= limit:
            break
    return derived[:limit]


def _supplement_with_inferred_competencies(
    role: str,
    task_df: pd.DataFrame,
    existing: list[dict[str, str]],
    llm_client: LLMClient | None,
    max_inferred: int = 4,
) -> list[dict[str, str]]:
    """Add clearly labeled unrated task-derived competencies when official Skills/Knowledge are absent."""
    records = list(existing)
    existing_names = {normalize_text(r["skill"]) for r in records}
    added = 0

    if llm_client is not None and llm_client.is_available and not task_df.empty:
        task_text = "\n".join(f"- {row['Task']}" for _, row in task_df.iterrows())
        prompt = f"""
Identify {max_inferred} important role-specific competencies required for this occupation:

ROLE:
{role}

CORE TASKS:
{task_text[:6000]}

Already identified O*NET items:
{json.dumps([r["skill"] for r in records[:15]])}

Return ONLY valid JSON:
{{
  "skills": [
    {{"skill": "...", "status": "Missing", "reason": "Core competency derived from role tasks."}}
  ]
}}
"""
        parsed = llm_client.complete_structured(
            prompt=prompt,
            schema=SkillListResponse,
            system_message="You are an occupational skills analyst. Return valid JSON only.",
            max_tokens=1500,
        )
        if parsed is not None:
            for item in parsed.skills:
                norm = normalize_text(item.skill)
                if norm and norm not in existing_names:
                    existing_names.add(norm)
                    records.append(
                        {
                            "skill": item.skill.strip(),
                            "category": "Inferred Competency",
                            "priority": "Unclassified",
                            "source": "LLM task-derived (not O*NET rated)",
                        }
                    )
                    added += 1
                    if added >= max_inferred:
                        break
            if added > 0:
                return records

    for sk in _extract_deterministic_task_competencies(role, task_df, limit=max_inferred):
        norm = normalize_text(sk)
        if norm not in existing_names:
            existing_names.add(norm)
            records.append(
                {
                    "skill": sk,
                    "category": "Inferred Competency",
                    "priority": "Unclassified",
                    "source": "Task-derived (not O*NET rated)",
                }
            )
            added += 1
            if added >= max_inferred:
                break
    return records


def _supplement_with_fallback(
    role: str,
    task_df: pd.DataFrame,
    existing: list[dict[str, str]],
    llm_client: LLMClient | None,
    max_skills: int,
) -> list[dict[str, str]]:
    """Supplement when O*NET catalogue has fewer than max_skills items."""
    needed = max(0, max_skills - len(existing))
    if needed == 0:
        return list(existing)
    return _supplement_with_inferred_competencies(
        role=role,
        task_df=task_df,
        existing=existing,
        llm_client=llm_client,
        max_inferred=needed,
    )[:max_skills]


def _strip_generic_suffix(norm_text: str) -> str:
    """Strip trailing generic category nouns like 'software' or 'tools' for exact category matching."""
    tokens = norm_text.split()
    while len(tokens) > 1 and tokens[-1] in {"software", "tool", "tools"}:
        tokens.pop()
    return " ".join(tokens)


def _score_skill_pair(
    req_variants: list[str],
    user_variants: list[str],
    emb_sim: float = 0.0,
    is_tech_stack: bool = False,
    have_threshold: float = 0.75,
) -> tuple[float, str]:
    """Compute similarity and interpretable match basis between one required skill and one user skill."""
    alias_sim = 0.0
    alias_basis = "Token overlap"
    for rv in req_variants:
        rv_base = _strip_generic_suffix(rv)
        for uv in user_variants:
            uv_base = _strip_generic_suffix(uv)
            if rv == uv or (rv_base and rv_base == uv_base):
                if 1.0 > alias_sim:
                    alias_sim = 1.0
                    alias_basis = "Exact/alias match"
            elif rv_base and uv_base and (
                any(
                    rv_base in {f"{uv_base} {s}", f"{s} {uv_base}"}
                    or uv_base in {f"{rv_base} {s}", f"{s} {rv_base}"}
                    for s, f in _SKILL_ALIASES.items()
                    if f == uv_base or f == rv_base or s == uv_base or s == rv_base
                )
            ):
                if 1.0 > alias_sim:
                    alias_sim = 1.0
                    alias_basis = "Exact/alias match"
            elif len(uv) >= 2 and (f" {uv} " in f" {rv} " or f" {rv} " in f" {uv} "):
                # Containment with extra product/vendor tokens is Partial overlap, never Have.
                if 0.65 > alias_sim:
                    alias_sim = 0.65
                    alias_basis = "Related product/token overlap"
            else:
                rt, ut = set(rv.split()), set(uv.split())
                if rt | ut:
                    jacc = min(0.65, len(rt & ut) / len(rt | ut))
                    if jacc > alias_sim:
                        alias_sim = jacc
                        alias_basis = "Token overlap"

    emb_clamped = min(1.0, max(0.0, emb_sim))
    if is_tech_stack and alias_sim < have_threshold:
        # Embedding similarity alone must not prove possession of a vendor-specific product.
        emb_clamped = min(emb_clamped, max(0.0, have_threshold - 0.01))

    if emb_clamped > alias_sim:
        return emb_clamped, "Semantic embedding similarity"
    return alias_sim, alias_basis


def analyze_skill_gaps(
    role: str,
    task_df: pd.DataFrame,
    user_skills_text: str,
    datasets: ONETDatasets,
    onet_code: str | None = None,
    embedder: Any | None = None,
    llm_client: LLMClient | None = None,
    have_threshold: float = 0.75,
    partial_threshold: float = 0.50,
    max_skills: int = 10,
) -> tuple[pd.DataFrame, list[str]]:
    """
    Match user skills against the COMPLETE occupation skill catalogue (not just top-10),
    surfacing all matched/partial user skills alongside the top-priority display profile.
    """
    catalogue, coverage_notes = extract_full_skill_catalogue(
        datasets=datasets, onet_code=onet_code, task_df=task_df
    )
    has_official_core = any(
        r.get("category") in {"Core & Transferable Competencies", "Knowledge Areas"}
        for r in catalogue
    )
    if not has_official_core:
        inferred_task_df = task_df
        if (inferred_task_df is None or inferred_task_df.empty) and onet_code and not datasets.task_statements.empty:
            inferred_task_df = datasets.task_statements[
                datasets.task_statements["O*NET-SOC Code"].astype(str) == str(onet_code)
            ]
        catalogue = _supplement_with_inferred_competencies(
            role=role,
            task_df=inferred_task_df if inferred_task_df is not None else pd.DataFrame(),
            existing=catalogue,
            llm_client=llm_client,
            max_inferred=4,
        )
    if len(catalogue) < max_skills:
        catalogue = _supplement_with_fallback(
            role=role,
            task_df=task_df,
            existing=catalogue,
            llm_client=llm_client,
            max_skills=max_skills,
        )

    display_recs = select_display_skills(catalogue, max_skills=max_skills)
    if len(display_recs) < max_skills:
        seen_disp = {normalize_text(r["skill"]) for r in display_recs}
        for r in catalogue:
            if normalize_text(r["skill"]) not in seen_disp:
                display_recs.append(r)
                seen_disp.add(normalize_text(r["skill"]))
            if len(display_recs) >= max_skills:
                break

    user_skills = parse_user_skills(user_skills_text)
    cols = [
        "Skill",
        "Category",
        "Priority",
        "Source",
        "Best_User_Match",
        "Similarity",
        "Status",
        "Reason",
    ]
    if not display_recs:
        return pd.DataFrame(columns=cols), coverage_notes

    if not user_skills:
        rows = [
            {
                "Skill": r["skill"],
                "Category": r.get("category", "Core & Transferable Competencies"),
                "Priority": r.get("priority", "Unclassified"),
                "Source": r["source"],
                "Best_User_Match": "—",
                "Similarity": 0.0,
                "Status": "Not provided",
                "Reason": "No current skills supplied; personalized gap assessment not yet completed.",
            }
            for r in display_recs
        ]
        return pd.DataFrame(rows, columns=cols), coverage_notes

    # Search against the FULL occupation skill catalogue
    cat_variants = [_expand_skill_variants(r["skill"]) for r in catalogue]
    user_variants = [_expand_skill_variants(u) for u in user_skills]

    emb_matrix: np.ndarray | None = None
    sim_method = "Alias + token overlap"
    if embedder is not None and catalogue:
        try:
            cat_embs = embedder.encode(
                [r["skill"] for r in catalogue],
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            ).astype("float32")
            user_embs = embedder.encode(
                user_skills,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            ).astype("float32")
            emb_matrix = np.dot(cat_embs, user_embs.T)
            sim_method = "Embedding + alias similarity (full catalogue)"
        except Exception:
            emb_matrix = None

    evaluated: list[tuple[dict[str, str], str, float, str, str]] = []
    for i, rec in enumerate(catalogue):
        best_user = user_skills[0]
        best_sim = 0.0
        best_basis = "Token overlap"
        is_tech = rec.get("category") == "Technical Skills & Software"
        for j, u_raw in enumerate(user_skills):
            e_sim = float(emb_matrix[i, j]) if emb_matrix is not None else 0.0
            score, basis = _score_skill_pair(
                cat_variants[i],
                user_variants[j],
                e_sim,
                is_tech_stack=is_tech,
                have_threshold=have_threshold,
            )
            if score > best_sim:
                best_sim = score
                best_user = u_raw
                best_basis = basis

        if best_sim >= have_threshold:
            status = "Have"
        elif best_sim >= partial_threshold:
            status = "Partial"
        else:
            status = "Missing"
        evaluated.append((rec, best_user, best_sim, status, best_basis))

    # Include Have matches, top display profile items, and capped Partial matches so
    # generic inputs do not flood the report with weak vendor-specific tools.
    display_norms = {normalize_text(r["skill"]) for r in display_recs}
    priority_rank = {"Core": 0, "Important": 1, "Optional": 2, "Unclassified": 3}
    final_rows = []
    seen_out: set[str] = set()

    def _build_row(
        rec: dict[str, str],
        best_user: str,
        best_sim: float,
        status: str,
        best_basis: str,
    ) -> dict[str, Any]:
        return {
            "Skill": rec["skill"],
            "Category": rec.get("category", "Core & Transferable Competencies"),
            "Priority": rec.get("priority", "Unclassified"),
            "Source": rec["source"],
            "Best_User_Match": best_user,
            "Similarity": round(float(best_sim), 3),
            "Status": status,
            "Reason": f"{best_basis} ({sim_method}): {best_sim:.3f} vs '{best_user}'",
        }

    # 1. Surface genuine Have matches anywhere in the full catalogue
    for rec, best_user, best_sim, status, best_basis in evaluated:
        norm = normalize_text(rec["skill"])
        if status == "Have" and norm not in seen_out:
            seen_out.add(norm)
            final_rows.append(_build_row(rec, best_user, best_sim, status, best_basis))

    # 2. Fill compact display profile items (Core/Important/Inferred/top Tech Stack)
    for rec, best_user, best_sim, status, best_basis in evaluated:
        norm = normalize_text(rec["skill"])
        if norm in display_norms and norm not in seen_out:
            seen_out.add(norm)
            final_rows.append(_build_row(rec, best_user, best_sim, status, best_basis))

    # 3. Surface up to 2 best Partial matches per user skill outside display_recs
    partial_cands = [
        item for item in evaluated
        if item[3] == "Partial" and normalize_text(item[0]["skill"]) not in seen_out
    ]
    partial_cands.sort(
        key=lambda item: (
            priority_rank.get(item[0].get("priority", "Unclassified"), 9),
            -item[2],
        )
    )
    partial_per_user: dict[str, int] = {}
    for rec, best_user, best_sim, status, best_basis in partial_cands:
        norm = normalize_text(rec["skill"])
        u_key = normalize_text(best_user)
        if partial_per_user.get(u_key, 0) >= 2:
            continue
        partial_per_user[u_key] = partial_per_user.get(u_key, 0) + 1
        seen_out.add(norm)
        final_rows.append(_build_row(rec, best_user, best_sim, status, best_basis))

    if len(catalogue) > len(display_recs):
        coverage_notes = list(coverage_notes) + [
            f"User skills were matched against the full {len(catalogue)}-item O*NET occupation catalogue "
            f"(not limited to the {len(display_recs)} compact display recommendations)."
        ]

    status_rank = {"Have": 0, "Missing": 1, "Partial": 2, "Not provided": 3}
    cat_rank = {
        "Technical Skills & Software": 0,
        "Knowledge Areas": 1,
        "Core & Transferable Competencies": 2,
        "Inferred Competency": 3,
    }
    final_rows.sort(
        key=lambda r: (
            priority_rank.get(r["Priority"], 9),
            cat_rank.get(r["Category"], 9),
            status_rank.get(r["Status"], 9),
            -float(r["Similarity"]),
        )
    )

    return pd.DataFrame(final_rows, columns=cols), coverage_notes
