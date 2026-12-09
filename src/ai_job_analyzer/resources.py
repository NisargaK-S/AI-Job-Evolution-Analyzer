"""Learning resource recommendations without fragile HTML scraping."""

from __future__ import annotations

import logging
import urllib.parse
from typing import Any

import pandas as pd
import requests

from .config import Settings

logger = logging.getLogger(__name__)


def build_platform_search_links(role: str, skill: str) -> list[dict[str, str]]:
    """
    Generate structured, role+skill-specific search links on recognized platforms.
    Explicitly marked as search links (not individually verified course pages).
    """
    role_skill = f"{role} {skill}".strip()
    q = urllib.parse.quote_plus(role_skill)

    return [
        {
            "title": f"Coursera search: {skill}",
            "url": f"https://www.coursera.org/search?query={q}",
            "provider": "Coursera (Search link)",
            "description": f"Search Coursera courses for '{role_skill}'.",
            "verified": "false",
        },
        {
            "title": f"edX search: {skill}",
            "url": f"https://www.edx.org/search?q={q}",
            "provider": "edX (Search link)",
            "description": f"Search edX programs for '{role_skill}'.",
            "verified": "false",
        },
        {
            "title": f"Udemy search: {skill}",
            "url": f"https://www.udemy.com/courses/search/?q={q}",
            "provider": "Udemy (Search link)",
            "description": f"Search Udemy courses for '{role_skill}'.",
            "verified": "false",
        },
        {
            "title": f"YouTube tutorials: {skill}",
            "url": f"https://www.youtube.com/results?search_query={q}",
            "provider": "YouTube (Search link)",
            "description": f"Search YouTube tutorials for '{role_skill}'.",
            "verified": "false",
        },
    ]


def _search_via_tavily(query: str, api_key: str, max_results: int = 3) -> list[dict[str, str]]:
    """Optional Tavily API search when TAVILY_API_KEY is configured."""
    if not api_key:
        return []
    try:
        resp = requests.post(
            "https://api.tavily.com/search",
            json={"api_key": api_key, "query": query, "max_results": max_results},
            timeout=8,
        )
        if resp.status_code != 200:
            return []
        data = resp.json()
        return [
            {
                "title": str(r.get("title", "")).strip(),
                "url": str(r.get("url", "")).strip(),
                "provider": "Tavily API result",
                "description": str(r.get("content", ""))[:200].strip(),
                "verified": "api",
            }
            for r in data.get("results", [])[:max_results]
            if r.get("title") and r.get("url")
        ]
    except Exception as exc:
        logger.warning("Optional Tavily search failed: %s", type(exc).__name__)
        return []


_BASELINE_LITERACY_SKILLS = frozenset(
    {
        "reading comprehension",
        "active listening",
        "speaking",
        "writing",
        "active learning",
    }
)


def _skill_why_it_matters(row: pd.Series, role: str) -> str:
    """Build an evidence-based rationale for why a skill appears in learning recommendations."""
    priority = str(row.get("Priority", "Unclassified")).strip()
    category = str(row.get("Category", "")).strip()
    source = str(row.get("Source", "O*NET")).strip()
    status = str(row.get("Status", "")).strip()
    if status == "Not provided":
        return f"Suggested {priority.lower()}-priority {category.lower() or 'skill'} for {role} ({source})."
    return f"{status} {priority.lower()}-priority {category.lower() or 'skill'} for {role} ({source})."


def get_learning_resources(
    role: str,
    skills_df: pd.DataFrame,
    settings: Settings | None = None,
    max_skills: int = 4,
) -> list[dict[str, Any]]:
    """
    Recommend learning resources for Missing and Partial skills (or suggested areas if Not provided).
    Prioritizes supported Core/Important technical & knowledge gaps and inferred competencies
    ahead of Unclassified software associations.
    """
    if skills_df.empty or "Status" not in skills_df.columns:
        return []

    def _tier_key(row: pd.Series) -> tuple[int, int, int]:
        status = str(row.get("Status", "")).strip()
        priority = str(row.get("Priority", "Unclassified")).strip()
        category = str(row.get("Category", "")).strip()
        skill_norm = str(row.get("Skill", "")).strip().lower()
        is_base = 1 if skill_norm in _BASELINE_LITERACY_SKILLS else 0
        is_supported = priority in {"Core", "Important"}
        is_optional = priority == "Optional"

        if status in {"Missing", "Not provided"}:
            if category == "Technical Skills & Software" and is_supported:
                tier = 0
            elif category == "Knowledge Areas" and is_supported:
                tier = 1
            elif category == "Inferred Competency":
                tier = 2
            elif category == "Core & Transferable Competencies" and is_supported:
                tier = 4
            elif is_optional and category == "Technical Skills & Software":
                tier = 5
            elif is_optional and category in {"Knowledge Areas", "Core & Transferable Competencies"}:
                tier = 6
            else:
                # Unclassified items are strictly lower-priority supplementary suggestions
                tier = 8
        elif status == "Partial":
            if is_supported or is_optional:
                tier = 3
            else:
                tier = 9
        else:
            tier = 99

        pr_order = {"Core": 0, "Important": 1, "Optional": 2, "Unclassified": 3}.get(priority, 9)
        return (tier, is_base, pr_order)

    def _select_targets(df: pd.DataFrame) -> pd.DataFrame:
        scored = df.copy()
        keys = [_tier_key(r) for _, r in scored.iterrows()]
        scored["__tier"] = [k[0] for k in keys]
        scored["__base"] = [k[1] for k in keys]
        scored["__pr"] = [k[2] for k in keys]
        scored = scored.sort_values(
            by=["__tier", "__base", "__pr"], kind="mergesort"
        )
        # Never let Unclassified entries fill all primary recommendation slots
        supported = scored[scored["Priority"] != "Unclassified"] if "Priority" in scored.columns else scored
        inferred = scored[scored["Category"] == "Inferred Competency"] if "Category" in scored.columns else pd.DataFrame()
        primary = pd.concat([supported, inferred]).drop_duplicates(subset=["Skill"]) if not inferred.empty else supported
        if len(primary) >= max_skills:
            return primary.sort_values(by=["__tier", "__base", "__pr"], kind="mergesort").head(max_skills)
        # Only allow up to 1 supplementary Unclassified item if primary items are scarce
        unclassified = scored[
            (scored["Priority"] == "Unclassified")
            & (scored.get("Category", "") != "Inferred Competency")
        ].head(1)
        combined = pd.concat([primary, unclassified]).drop_duplicates(subset=["Skill"])
        return combined.sort_values(by=["__tier", "__base", "__pr"], kind="mergesort").head(max_skills)

    candidates = skills_df[skills_df["Status"].isin(["Missing", "Partial"])].copy()
    if not candidates.empty:
        target_rows = _select_targets(candidates)
        mode = "personalized_gaps"
    else:
        not_provided = skills_df[skills_df["Status"] == "Not provided"].copy()
        if not_provided.empty:
            return []
        target_rows = _select_targets(not_provided)
        mode = "suggested_profile"

    tavily_key = settings.tavily_api_key if settings else ""
    resources: list[dict[str, Any]] = []

    for _, row in target_rows.iterrows():
        skill = str(row["Skill"]).strip()
        status = str(row["Status"]).strip()
        if not skill:
            continue
        why = _skill_why_it_matters(row, role)

        api_results = _search_via_tavily(
            f"{role} {skill} official documentation or course", tavily_key, max_results=2
        )
        for item in api_results:
            resources.append(
                {"skill": skill, "status": status, "why_it_matters": why, "mode": mode, **item}
            )

        for link in build_platform_search_links(role, skill)[:3]:
            resources.append(
                {"skill": skill, "status": status, "why_it_matters": why, "mode": mode, **link}
            )

    return resources
