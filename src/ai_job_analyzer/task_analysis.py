"""Task generation (O*NET + LLM/deterministic fallback) and task-level AI signal extraction."""

from __future__ import annotations

import json
import re
import pandas as pd

from .data_loader import ONETDatasets, get_onet_tasks_with_ratings
from .llm_client import LLMClient
from .scoring import compute_task_exposure_score
from .validation import TaskListResponse, validate_task_signals_payload


def generate_generic_tasks(
    role: str,
    job_description: str = "",
    llm_client: LLMClient | None = None,
    max_tasks: int = 8,
    rag_context: str = "",
) -> tuple[pd.DataFrame, str]:
    """
    Generate realistic tasks when O*NET does not provide a reliable match.
    Falls back to deterministic role templates if the LLM is unavailable.
    """
    if llm_client is not None and llm_client.is_available:
        desc_part = (
            f"\nJob description provided by user:\n{job_description[:2500]}\n"
            if job_description.strip()
            else ""
        )
        rag_part = (
            f"\nOptional retrieved occupational reference context (supporting only, not official O*NET tasks for this role):\n{rag_context[:2500]}\n"
            if rag_context.strip()
            else ""
        )
        prompt = f"""
You are analyzing the occupational tasks of this job:

JOB ROLE:
{role}
{desc_part}{rag_part}
Generate up to {max_tasks} realistic and distinct core tasks performed in this occupation.
The tasks must describe WORK ACTIVITIES, not skills.

Return ONLY valid JSON:
{{
  "tasks": [
    {{"task_id": 1, "task": "..."}}
  ]
}}
"""
        parsed = llm_client.complete_structured(
            prompt=prompt,
            schema=TaskListResponse,
            system_message="You are an occupational analysis expert. Return valid JSON only.",
            max_tokens=2500,
        )
        if parsed is not None and len(parsed.tasks) >= 4:
            rows = [
                {
                    "Task ID": idx,
                    "Task": item.task,
                    "Importance": 1.0,
                    "Relevance": 1.0,
                    "Frequency": 1.0,
                    "Task_Priority": 1.0,
                    "Ratings_Source": "Equal-weight (LLM supplementary estimate)",
                    "Task_Provenance": "AI-Generated Supplementary Task",
                }
                for idx, item in enumerate(parsed.tasks[:max_tasks], start=1)
            ]
            return pd.DataFrame(rows), "AI-Generated Supplementary Task (Requires Validation)"

    # Deterministic fallback
    role_clean = role.strip() or "worker"
    role_lower = role_clean.lower()
    fallback_tasks = [
        f"Perform the core day-to-day work activities required of a {role_clean}.",
        f"Assess requirements and determine the appropriate approach for {role_lower} work.",
        f"Use relevant tools, equipment, methods, or technology required in {role_lower} work.",
        f"Inspect or evaluate the quality of completed {role_lower} work.",
        "Communicate with clients, colleagues, stakeholders, or team members.",
        "Resolve problems and unexpected issues encountered during work.",
        "Maintain required records, documentation, or work outputs.",
        "Apply professional standards, safety practices, and role-specific procedures.",
    ][:max_tasks]

    rows = [
        {
            "Task ID": idx,
            "Task": task,
            "Importance": 1.0,
            "Relevance": 1.0,
            "Frequency": 1.0,
            "Task_Priority": 1.0,
            "Ratings_Source": "Equal-weight (Deterministic fallback)",
            "Task_Provenance": "Offline Template Task (No O*NET Tasks)",
        }
        for idx, task in enumerate(fallback_tasks, start=1)
    ]
    return pd.DataFrame(rows), "Deterministic fallback"


_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*•–—]+|\d+[.):-])\s*(.+)$")
_INLINE_NUM_RE = re.compile(r"(?:(?<=[:;])|(?<=\s))\s*(\d+[.)])\s+")
_INTRO_SUMMARY_RE = re.compile(
    r"^(?:a|an|the)\s+[A-Za-z0-9 /&,-]{2,60}\s+"
    r"(?:is|are|designs|implements|builds|manages|works|helps|supports|leads|focuses|serves|acts)\b",
    re.IGNORECASE,
)


def _unwrap_prose_lines(lines: list[str]) -> list[str]:
    """Merge wrapped continuation lines into complete sentences/paragraphs."""
    merged: list[str] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            if merged and merged[-1] != "":
                merged.append("")
            continue
        if merged and merged[-1] != "" and not re.search(r"[.!?:;]$", merged[-1]):
            merged[-1] = f"{merged[-1]} {line}"
        else:
            merged.append(line)
    return [m for m in merged if m]


def extract_user_supplied_tasks(job_description: str, max_tasks: int = 8) -> pd.DataFrame:
    """
    Extract user-supplied task statements from a custom job description without
    fabricating generic template tasks or splitting wrapped introductory prose.
    """
    desc = str(job_description or "").strip()
    cols = [
        "Task ID",
        "Task",
        "Importance",
        "Relevance",
        "Frequency",
        "Task_Priority",
        "Ratings_Source",
        "Task_Provenance",
    ]
    if not desc:
        return pd.DataFrame(columns=cols)

    # Split inline numbered list items (e.g., "Tasks: 1. Foo 2. Bar") onto separate lines
    normalized_lines: list[str] = []
    for raw_line in desc.splitlines():
        if re.search(r"(?:^|\s)\d+[.)]\s+.+\s+\d+[.)]\s+", raw_line):
            parts = _INLINE_NUM_RE.sub(r"\n\1 ", raw_line).splitlines()
            normalized_lines.extend(parts)
        else:
            normalized_lines.append(raw_line)

    explicit_items: list[str] = []
    prose_lines: list[str] = []
    in_list_item = False
    pending_list_prefix = False

    for raw_line in normalized_lines:
        line = raw_line.strip()
        if not line:
            in_list_item = False
            pending_list_prefix = False
            prose_lines.append("")
            continue
        if re.fullmatch(r"(?:[-*•–—]+|\d+[.):-])", line):
            pending_list_prefix = True
            in_list_item = True
            continue
        if pending_list_prefix:
            explicit_items.append(line)
            pending_list_prefix = False
            in_list_item = True
            continue
        m = _LIST_ITEM_RE.match(line)
        if m:
            explicit_items.append(m.group(1).strip())
            in_list_item = True
        elif in_list_item and explicit_items and not re.search(r"[.!?:;]$", explicit_items[-1]):
            # Wrapped continuation of the previous bulleted/numbered task
            explicit_items[-1] = f"{explicit_items[-1]} {line}"
        else:
            in_list_item = False
            prose_lines.append(line)

    is_explicit_list = bool(explicit_items)
    if is_explicit_list:
        candidates = explicit_items
    else:
        unwrapped = _unwrap_prose_lines(prose_lines)
        raw_sentences: list[str] = []
        for block in unwrapped:
            raw_sentences.extend(re.split(r"(?<=[.!?])\s+|;+", block))
        non_intro = [s for s in raw_sentences if not _INTRO_SUMMARY_RE.match(s.strip())]
        candidates = non_intro if non_intro else []

    seen: set[str] = set()
    cleaned: list[str] = []
    min_chars = 8 if is_explicit_list else 12
    min_words = 2 if is_explicit_list else 3
    for part in candidates:
        item = re.sub(r"^\s*(?:[-*•–—]+|\d+[.):-])\s*", "", part).strip()
        if len(item) < min_chars or len(item.split()) < min_words:
            continue
        key = item.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(item)
        if len(cleaned) >= max_tasks:
            break

    if not cleaned:
        return pd.DataFrame(columns=cols)

    rows = [
        {
            "Task ID": idx,
            "Task": task,
            "Importance": 1.0,
            "Relevance": 1.0,
            "Frequency": 1.0,
            "Task_Priority": 1.0,
            "Ratings_Source": "Equal-weight (User-supplied custom tasks)",
            "Task_Provenance": "User-Supplied Task",
        }
        for idx, task in enumerate(cleaned, start=1)
    ]
    return pd.DataFrame(rows)


def has_sufficient_custom_input(job_description: str, extracted_tasks_df: pd.DataFrame) -> bool:
    """
    Return True when a custom/unrecognized occupation has substantive user-supplied
    task statements (not a bare title or introductory summary alone).
    """
    desc = str(job_description or "").strip()
    return not extracted_tasks_df.empty and len(desc) >= 35


def build_role_tasks(
    role: str,
    onet_code: str | None,
    datasets: ONETDatasets,
    job_description: str = "",
    llm_client: LLMClient | None = None,
    max_tasks: int = 8,
    rag_context: str = "",
) -> tuple[pd.DataFrame, str]:
    """Build the task DataFrame from O*NET (with task_ratings) or fallback."""
    if onet_code:
        onet_tasks = get_onet_tasks_with_ratings(
            datasets=datasets,
            onet_code=onet_code,
            max_tasks=max_tasks,
        )
        if len(onet_tasks) >= 1:
            onet_tasks = onet_tasks.copy()
            onet_tasks["Task_Provenance"] = "O*NET Official Task"
            return onet_tasks, "O*NET"

    return generate_generic_tasks(
        role=role,
        job_description=job_description,
        llm_client=llm_client,
        max_tasks=max_tasks,
        rag_context=rag_context,
    )


_FALLBACK_TIER_SPECS: tuple[tuple[str, int, int, int], ...] = (
    ("physical/judgment tier", 2, 2, 4),
    ("mixed/balanced tier", 3, 3, 3),
    ("digital/analytical tier", 4, 4, 3),
)

FALLBACK_RUBRIC_TIERS: tuple[dict[str, float | int | str], ...] = tuple(
    {
        "label": label,
        "tool_coverage": t,
        "trend_momentum": m,
        "judgment_reliance": j,
        "exposure_score": compute_task_exposure_score(t, m, j),
    }
    for label, t, m, j in _FALLBACK_TIER_SPECS
)


def get_fallback_tier_summary() -> str:
    """Return the exact reachable fallback exposure tiers formatted from scoring constants."""
    return " / ".join(f"{tier['exposure_score']:.1f}" for tier in FALLBACK_RUBRIC_TIERS)


_WET_LAB_CONTEXT_RE = re.compile(
    r"\b(?:chemical analysis|chemical samples?|body fluids|biological material|blood samples?|urine|"
    r"spinal fluid|microscopic|microscopy|microscope|laboratory|cells|morphology|reagents?|specimens?|"
    r"spectrophotometers?|calorimeters?|photometers?|analyzers?)\b"
)

_DIGITAL_PHRASES: tuple[str, ...] = (
    "into computers",
    "into a computer",
    "provide technical support",
    "technical support for",
    "maintain or update business intelligence",
    "generate standard or custom reports",
    "analyze data",
    "process data",
    "manipulate data",
    "clean and manipulate",
    "raw data",
    "data-driven",
    "use software",
    "digital system",
    "digital information",
    "digital measurement",
    "geographic data",
    "geographic maps",
    "land-use data",
    "land use data",
    "probability tables",
    "statistical information",
    "mortality and accident",
    "premium rates",
    "cash reserves",
)

_DIGITAL_WORDS = re.compile(
    r"\b(?:computer|computers|software|database|databases|spreadsheet|spreadsheets|"
    r"gis|sql|algorithm|algorithms|automated|automation|query|queries|"
    r"code|coding|program|programming|statistical|statistics|estimate|forecast|"
    r"forecasting|calculate|calculations|modeling|modelling|simulate|simulation|"
    r"compile|digital|quantitative|liabilities|actuarial)\b"
)

_DIGITAL_SYSTEM_ACTION_RE = re.compile(
    r"\b(?:provide technical support|maintain or update|update|generate|summarize|summarizing)\b[^.;]{0,60}\b(?:reports?|dashboards?|tools|databases?|systems?|data)\b"
)
_CONTEXTUAL_DIGITAL_RE = re.compile(r"\b(?:analyze|analysis|data)\b")
_COMPUTER_ENTRY_RE = re.compile(r"\b(?:computer|computers|software|database|databases|digital|gis|sql)\b")
_SCHOLARLY_READ_CONTEXT_RE = re.compile(
    r"\b(?:current literature|professional literature|professional journals|journals)\b"
)
_SPEC_DOC_CONTEXT_RE = re.compile(r"\b(?:document specifications|specifications for)\b")
_SOURCE_GATHERING_RE = re.compile(
    r"\b(?:from available|public information|public sources|purchased sources|field reports|gather and evaluate information)\b"
)

_PHYSICAL_PHRASES: tuple[str, ...] = (
    "hand or power tools",
    "power tools",
    "using tools",
    "pipe sections",
    "pipe assemblies",
    "underground storm",
    "body fluids",
    "biological material",
    "blood samples",
    "chemical samples",
    "laboratory instruments",
    "collect and study blood",
    "collect blood",
    "chemical analysis of body fluids",
    "chemical content or reaction",
)

_PHYSICAL_ACTION_WORDS = re.compile(
    r"\b(?:cut|cutting|thread|threading|hammer|hammering|bend|bending|weld|welding|"
    r"solder|soldering|assemble|assembling|install|installing|repair|repairing|"
    r"lift|lifting|carry|carrying|dig|excavate|microscopic|microscopy)\b"
)

_PHYSICAL_EQUIP_ACTION_RE = re.compile(
    r"\b(?:operate|set up|calibrate|maintain|clean)\b[^.;]{0,60}\b(?:equipment|machinery|apparatus|analyzers?|spectrophotometers?|calorimeters?|photometers?)\b"
)
_SUPERVISED_SUBORDINATE_RE = re.compile(
    r"\b(?:direct|supervise)\s+(?:helpers|workers|assistants|staff|students)\s+(?:engaged in|performing|who)\b[^.;]*"
)
_PHYSICAL_DRIVE_RE = re.compile(r"(?<!-)\b(?:drive|driving)\b")
_PHYSICAL_CLEAN_RE = re.compile(r"\b(?:clean|cleaning)\b")
_DATA_CLEAN_CONTEXT_RE = re.compile(
    r"\b(?:raw data|clean data|data cleaning|clean and manipulate|datasets?|records?|files?)\b"
)

_JUDGMENT_PHRASES: tuple[str, ...] = (
    "according to specifications",
    "based on specifications",
    "document specifications",
    "business strategy",
    "strategy implications",
    "consistent with defined needs",
    "defined needs",
    "defined requirements",
    "against defined",
    "data quality",
    "verify data quality",
    "review blueprints",
    "interpret plans",
    "interpret blueprints",
    "building codes",
    "code compliance",
    "safety and code",
    "site conditions",
    "make decisions",
    "environmental impact",
    "project feasibility",
    "quality assurance",
    "abnormal findings",
    "remedial actions",
    "conditional approval",
    "approval or denial",
    "approval, denial",
    "company policy",
    "plans and policies",
    "plans or policies",
    "manage risks",
    "pension plans",
    "insurance, annuity",
)

_JUDGMENT_WORDS = re.compile(
    r"\b(?:evaluate|assess|interpret|approve|deny|select|reject|diagnose|diagnosis|"
    r"verify|feasibility|suitability|blueprints|blueprint|specifications|compliance|"
    r"standards|regulations|recommend|recommendations|policy|policies|risk|risks|"
    r"accuracy|judgment|decision|decisions|determine|strategic|strategy|requirements|validate|validating)\b"
)

_COMMUNICATION_PHRASES: tuple[str, ...] = (
    "public meetings",
    "community disputes",
    "direct helpers",
    "work with stakeholders",
    "multidisciplinary teams",
    "explain regulations",
    "explain complex",
    "advise clients",
    "provide advice to clients",
    "advise planning",
    "confer with",
    "discuss project",
    "discuss with",
    "collaborate with",
    "coordinate with",
    "coordinate workers",
    "deliver lectures",
    "class discussions",
    "moderate class",
    "talking with colleagues",
    "professional conferences",
    "provide feedback",
)

_COMMUNICATION_WORDS = re.compile(
    r"\b(?:advise|consult|explain|discuss|confer|communicate|collaborate|"
    r"mediate|negotiate|supervise|direct|present|teach|teaching|instruct|instruction|"
    r"lectures|lecture|facilitate|moderate)\b"
)

_ADMIN_PHRASES: tuple[str, ...] = (
    "daily logs",
    "inspection logs",
    "inspection records",
    "maintenance records",
    "maintain records",
    "maintain daily",
    "prepare reports",
    "generate standard or custom reports",
    "document findings",
    "document specifications",
    "enter data",
    "enter clinical",
    "enter laboratory",
    "issue permits",
    "issue construction permits",
    "administer government",
    "course materials",
    "timely flow",
    "coordinate tests",
)

_ADMIN_WORDS = re.compile(
    r"\b(?:logs|records|permits|permit|administer|documentation|document|requisition|"
    r"photographs|syllabi|syllabus|handouts|assignments|manage)\b"
)

_MEASUREMENT_PHRASES: tuple[str, ...] = (
    "quality assurance",
    "verify accuracy",
    "check the accuracy",
    "check conformity",
    "read meters",
    "study blood",
    "number of cells",
    "monitor operations",
    "monitor installation",
    "monitor quality",
    "measuring instruments",
    "locate and mark",
    "evaluate and grade",
    "grade students",
    "coordinate tests",
    "conduct or coordinate tests",
    "data quality",
    "verify data quality",
    "consistent with defined needs",
)

_MEASUREMENT_WORDS = re.compile(
    r"\b(?:measure|measuring|dimensions|quantities|calibrate|monitor|microscopic|microscopy|"
    r"microscope|accuracy|conformity|inspect|inspection|meters|instruments|grade|grading|exams|tests)\b"
)

_RESEARCH_PHRASES: tuple[str, ...] = (
    "conduct research",
    "publish findings",
    "current literature",
    "professional literature",
    "keep abreast of developments",
    "professional journals",
    "geographic trends",
    "industry or geographic trends",
    "interpret industry trends",
    "gather and evaluate information",
    "public information",
    "public sources",
    "purchased sources",
    "field reports",
    "from available industry reports",
    "study blood",
    "chemical analysis",
    "biological material",
)

_RESEARCH_WORDS = re.compile(
    r"\b(?:research|investigate|investigation|literature|journals|findings|publish|trends|gather)\b"
)


def classify_task_evidence(task_text: str) -> dict[str, list[str]]:
    """
    Classify an O*NET task across seven contextual evidence dimensions:
    digital, physical, judgment, communication, administration, measurement, and research.
    Generic nouns (e.g., pipe, plumbing, construction, equipment, inspect, maintain)
    and subordinate helper clauses do not independently trigger physical evidence.
    """
    empty = {
        "digital": [],
        "physical": [],
        "judgment": [],
        "communication": [],
        "administration": [],
        "measurement": [],
        "research": [],
    }
    text = str(task_text or "").lower().strip()
    if not text:
        return empty

    is_wet_lab = bool(_WET_LAB_CONTEXT_RE.search(text))
    has_computer_entry = bool(_COMPUTER_ENTRY_RE.search(text))
    is_scholarly_read = bool(_SCHOLARLY_READ_CONTEXT_RE.search(text))
    is_spec_doc = bool(_SPEC_DOC_CONTEXT_RE.search(text))
    is_source_gathering = bool(_SOURCE_GATHERING_RE.search(text))
    # Remove subordinate clause describing helpers' physical duties when evaluating the worker's own physical execution
    actor_text = _SUPERVISED_SUBORDINATE_RE.sub(" ", text)

    # 1. Digital & information-processing
    digital_hits: list[str] = [p for p in _DIGITAL_PHRASES if p in text]
    digital_hits.extend(_DIGITAL_WORDS.findall(text))
    if not is_spec_doc and not is_wet_lab and _DIGITAL_SYSTEM_ACTION_RE.search(text):
        digital_hits.append("digital system/report action")
    if (not is_wet_lab and not is_scholarly_read and not is_spec_doc and not is_source_gathering) or has_computer_entry:
        digital_hits.extend(_CONTEXTUAL_DIGITAL_RE.findall(text))

    # 2. Physical & hands-on execution (worker's own action + context required)
    physical_hits: list[str] = [p for p in _PHYSICAL_PHRASES if p in actor_text]
    physical_hits.extend(_PHYSICAL_ACTION_WORDS.findall(actor_text))
    if _PHYSICAL_EQUIP_ACTION_RE.search(actor_text):
        physical_hits.append("operate/maintain physical equipment")
    if _PHYSICAL_DRIVE_RE.search(actor_text):
        physical_hits.extend(_PHYSICAL_DRIVE_RE.findall(actor_text))
    if _PHYSICAL_CLEAN_RE.search(actor_text) and not _DATA_CLEAN_CONTEXT_RE.search(actor_text) and not is_wet_lab:
        physical_hits.extend(_PHYSICAL_CLEAN_RE.findall(actor_text))

    # 3. Judgment & decision-making
    judgment_hits: list[str] = [p for p in _JUDGMENT_PHRASES if p in text]
    judgment_hits.extend(_JUDGMENT_WORDS.findall(text))

    # 4. Communication, instruction & collaboration
    comm_hits: list[str] = [p for p in _COMMUNICATION_PHRASES if p in text]
    comm_hits.extend(_COMMUNICATION_WORDS.findall(text))

    # 5. Administration, planning & coordination
    admin_hits: list[str] = [p for p in _ADMIN_PHRASES if p in text]
    admin_hits.extend(_ADMIN_WORDS.findall(text))

    # 6. Measurement, testing & assessment
    meas_hits: list[str] = [p for p in _MEASUREMENT_PHRASES if p in text]
    meas_hits.extend(_MEASUREMENT_WORDS.findall(text))

    # 7. Research, investigation & analysis
    research_hits: list[str] = [p for p in _RESEARCH_PHRASES if p in text]
    research_hits.extend(_RESEARCH_WORDS.findall(text))

    return {
        "digital": list(dict.fromkeys(digital_hits)),
        "physical": list(dict.fromkeys(physical_hits)),
        "judgment": list(dict.fromkeys(judgment_hits)),
        "communication": list(dict.fromkeys(comm_hits)),
        "administration": list(dict.fromkeys(admin_hits)),
        "measurement": list(dict.fromkeys(meas_hits)),
        "research": list(dict.fromkeys(research_hits)),
    }


def _deterministic_signal_fallback(
    tasks_df: pd.DataFrame,
    rag_context: str = "",
) -> pd.DataFrame:
    """Conservative, context-aware 7-dimension fallback when LLM is unavailable."""
    rows = []
    for _, row in tasks_df.iterrows():
        cues = classify_task_evidence(str(row["Task"]))
        dig_hits = cues["digital"]
        phys_hits = cues["physical"]
        judg_hits = cues["judgment"]
        comm_hits = cues["communication"]
        admin_hits = cues["administration"]
        meas_hits = cues["measurement"]
        res_hits = cues["research"]

        dig = len(dig_hits)
        phys = len(phys_hits)
        judg = len(judg_hits)
        comm = len(comm_hits)
        admin = len(admin_hits)
        meas = len(meas_hits)
        res = len(res_hits)
        total = dig + phys + judg + comm + admin + meas + res

        active_dims = [
            dim
            for dim, hits in (
                ("digital", dig_hits),
                ("physical", phys_hits),
                ("judgment", judg_hits),
                ("communication", comm_hits),
                ("administration", admin_hits),
                ("measurement", meas_hits),
                ("research", res_hits),
            )
            if hits
        ]

        if total == 0:
            t: float | None = None
            m: float | None = None
            j: float | None = None
            rationale = (
                "Insufficient evidence in offline heuristic: no digital, physical, judgment, "
                "communication, administrative, measurement, or research activities recognized "
                "(LLM unavailable; excluded from aggregate score)."
            )
            sig_status = "Insufficient evidence"
            prov = "Insufficient evidence"
        elif phys > 0 and dig == 0:
            t, m, j = 2, 2, 4
            tier = "physical/hands-on tier"
            sig_status = "Fallback"
            prov = "Offline Heuristic Classification"
        elif phys > 0 and dig > 0:
            # Physical operation/calibration paired with digital/computer-controlled tools is mixed, never purely digital
            t, m, j = 3, 3, 3
            tier = "mixed physical + digital tier"
            sig_status = "Fallback"
            prov = "Offline Heuristic Classification"
        elif meas > 0 and judg > 0 and phys == 0 and comm == 0 and dig == 0 and (
            admin > 0 or "data quality" in cues["judgment"] or "defined needs" in cues["judgment"] or "defined requirements" in cues["judgment"]
        ):
            t, m, j = 3, 3, 3
            tier = "mixed validation/testing tier"
            sig_status = "Fallback"
            prov = "Offline Heuristic Classification"
        elif (judg > 0 or comm > 0 or res > 0) and dig == 0:
            t, m, j = 2, 2, 4
            tier = "judgment/instruction/research tier"
            sig_status = "Fallback"
            prov = "Offline Heuristic Classification"
        elif dig > 0 and judg == 0 and comm == 0 and res == 0:
            t, m, j = 4, 4, 3
            tier = "digital/analytical tier"
            sig_status = "Fallback"
            prov = "Offline Heuristic Classification"
        elif dig > 0 and comm == 0 and judg <= 1 and res <= 1 and dig >= 2:
            t, m, j = 4, 4, 3
            tier = "digital-dominant mixed tier"
            sig_status = "Fallback"
            prov = "Offline Heuristic Classification"
        elif dig > 0 and (judg > 0 or comm > 0 or res > 0):
            t, m, j = 3, 3, 3
            tier = "mixed analytical + judgment/research tier"
            sig_status = "Fallback"
            prov = "Offline Heuristic Classification"
        else:
            t, m, j = 3, 3, 3
            tier = "mixed administrative/measurement tier"
            sig_status = "Fallback"
            prov = "Offline Heuristic Classification"

        if sig_status == "Fallback":
            dim_descriptions = {
                "digital": "digital/system processing",
                "physical": "physical execution",
                "judgment": "evaluative/strategic judgment",
                "communication": "communication/instruction",
                "administration": "documentation/coordination",
                "measurement": "testing/measurement",
                "research": "research/information gathering",
            }
            summary_clauses = [
                f"{dim_descriptions[dim]} ({', '.join(cues[dim][:2])})"
                for dim in active_dims
            ]
            rationale = (
                f"Offline heuristic ({tier}): recognized {'; '.join(summary_clauses)} "
                f"[{', '.join(active_dims)}] -> T={t}, M={m}, J={j}."
            )

        rows.append(
            {
                "Task ID": int(row["Task ID"]),
                "tool_coverage": t,
                "trend_momentum": m,
                "judgment_reliance": j,
                "rationale": rationale,
                "Signal_Status": sig_status,
                "Evidence_Dimensions": ", ".join(active_dims) if active_dims else "none",
                "Classification_Provenance": prov,
            }
        )
    return pd.DataFrame(rows)


def score_tasks_with_llm(
    role: str,
    tasks_df: pd.DataFrame,
    rag_context: str = "",
    llm_client: LLMClient | None = None,
) -> pd.DataFrame:
    """Extract 1-5 task signals via structured LLM call, falling back deterministically."""
    if tasks_df.empty:
        return pd.DataFrame()

    if llm_client is not None and llm_client.is_available:
        task_payload = [
            {"task_id": int(row["Task ID"]), "task": str(row["Task"])}
            for _, row in tasks_df.iterrows()
        ]
        expected_ids = [item["task_id"] for item in task_payload]

        prompt = f"""
Analyze AI exposure for the occupation:

ROLE:
{role}

TASKS:
{json.dumps(task_payload, indent=2)}

Optional O*NET context:
{rag_context[:6000]}

For EVERY task_id above, provide:
- evidence_dimensions: subset of ["digital", "physical", "judgment", "communication", "administration", "measurement", "research"]
- tool_coverage (T): integer 1-5 (1 = very little existing software/AI capability, 5 = strong existing AI/software capability)
- trend_momentum (M): integer 1-5 (1 = little current movement toward automation, 5 = strong movement toward automation)
- judgment_reliance (J): integer 1-5 (1 = little human judgment/context/accountability, 5 = high human judgment/context/accountability/physical presence)
- rationale: concise explanation grounded in the task description and context

Return ONLY valid JSON:
{{
  "task_signals": [
    {{
      "task_id": 1,
      "evidence_dimensions": ["digital"],
      "tool_coverage": 1,
      "trend_momentum": 1,
      "judgment_reliance": 1,
      "rationale": "..."
    }}
  ]
}}
"""
        validated = llm_client.complete_structured(
            prompt=prompt,
            schema=None,  # type: ignore[arg-type]
            system_message=(
                "You are an occupational AI-exposure analyst. "
                "Use conservative, task-level reasoning grounded in the provided tasks and context. Return valid JSON only."
            ),
            max_tokens=4500,
            extra_validator=lambda payload: validate_task_signals_payload(
                payload, expected_ids
            ),
        )
        if validated is not None:
            records = [
                {
                    "Task ID": item.task_id,
                    "tool_coverage": item.tool_coverage,
                    "trend_momentum": item.trend_momentum,
                    "judgment_reliance": item.judgment_reliance,
                    "rationale": item.rationale,
                    "Signal_Status": "LLM",
                    "Evidence_Dimensions": ", ".join(item.evidence_dimensions) if item.evidence_dimensions else "LLM-assessed",
                    "Classification_Provenance": "LLM-Assisted Classification",
                }
                for item in validated.task_signals
            ]
            return pd.DataFrame(records)

    return _deterministic_signal_fallback(tasks_df, rag_context=rag_context)
