"""Ranked top-3 O*NET occupation matching with canonical title preference, tie-breaking, and caching."""

from __future__ import annotations

import difflib
from collections import Counter
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .data_loader import ONETDatasets, normalize_text

_STOPWORDS = frozenset(
    {"and", "or", "the", "of", "in", "for", "to", "a", "an", "with", "except", "all", "other", "as"}
)


@dataclass(frozen=True)
class OccupationCandidate:
    onet_code: str
    onet_title: str
    matched_alias: str
    similarity_score: float
    match_type: str
    explanation: str = ""


def _stem_token(tok: str) -> str:
    """Lightweight plural-to-singular normalization for occupation titles."""
    if len(tok) <= 3:
        return tok
    if tok.endswith("ies") and len(tok) > 4:
        return tok[:-3] + "y"
    if tok.endswith("s") and not tok.endswith(("ss", "us", "is")):
        return tok[:-1]
    return tok


def _stem_phrase(norm_text: str) -> str:
    return " ".join(_stem_token(t) for t in norm_text.split() if t)


def _token_similarity(q_tokens: set[str], c_tokens: set[str]) -> float:
    if not q_tokens or not c_tokens:
        return 0.0
    intersection = len(q_tokens & c_tokens)
    if intersection == 0:
        return 0.0
    jaccard = intersection / len(q_tokens | c_tokens)
    containment = intersection / len(q_tokens)
    return 0.6 * jaccard + 0.4 * containment


@dataclass
class _TitleIndex:
    records: list[tuple[str, str, str, str, str, bool, int]]
    token_to_indices: dict[str, list[int]]
    canonical_map: dict[str, tuple[str, str]]  # code -> (title, description)


def _get_or_build_index(datasets: ONETDatasets) -> _TitleIndex:
    """Build and cache the searchable title + inverted token index on the datasets instance."""
    cached = getattr(datasets, "_title_index_cache", None)
    if cached is not None:
        return cached

    canonical_map: dict[str, tuple[str, str]] = {}
    if not datasets.occupation_data.empty:
        for _, row in datasets.occupation_data.iterrows():
            code = str(row["O*NET-SOC Code"]).strip()
            title = str(row["Title"]).strip()
            desc = str(row.get("Description", "")).strip()
            if code and title:
                canonical_map[code] = (title, desc)

    seen_pairs: set[tuple[str, str]] = set()
    records: list[tuple[str, str, str, str, str, bool, int]] = []
    token_to_indices: dict[str, list[int]] = {}

    def _add_record(
        code: str, title: str, alias: str, norm: str, is_canon: bool, source_count: int
    ) -> None:
        if not code or not norm:
            return
        pair = (code, norm)
        if pair in seen_pairs:
            return
        seen_pairs.add(pair)
        stemmed = _stem_phrase(norm)
        idx = len(records)
        records.append((code, title, alias, norm, stemmed, is_canon, source_count))
        for tok in set(norm.split()) | set(stemmed.split()):
            token_to_indices.setdefault(tok, []).append(idx)

    # 1. Canonical occupation titles first
    for code, (title, _) in canonical_map.items():
        _add_record(code, title, title, normalize_text(title), True, 3)

    # 2. Alternate/reported titles from job_titles.csv
    if not datasets.job_titles.empty:
        jt = datasets.job_titles
        codes = jt["O*NET-SOC Code"].astype(str).tolist()
        titles = jt["Title"].astype(str).tolist()
        sources_col = (
            jt["Source(s)"].fillna("").astype(str).tolist()
            if "Source(s)" in jt.columns
            else [""] * len(jt)
        )
        for col, norm_col in [
            ("Job Title", "__normalized_job_title"),
            ("Title", "__normalized_title"),
            ("Short Title", "__normalized_short_title"),
        ]:
            if col not in jt.columns:
                continue
            aliases = jt[col].astype(str).tolist()
            norms = (
                jt[norm_col].astype(str).tolist()
                if norm_col in jt.columns
                else [normalize_text(a) for a in aliases]
            )
            for code, title, alias, norm, src in zip(codes, titles, aliases, norms, sources_col):
                src_count = len([s for s in src.split(",") if s.strip()]) if src else 1
                _add_record(code, title, alias, norm, False, src_count)

    index = _TitleIndex(
        records=records,
        token_to_indices=token_to_indices,
        canonical_map=canonical_map,
    )
    setattr(datasets, "_title_index_cache", index)
    return index


def rank_occupation_candidates(
    job_input: str,
    datasets: ONETDatasets,
    top_n: int = 3,
    min_score: float = 0.45,
    embedder: Any | None = None,
) -> list[OccupationCandidate]:
    """
    Return top-N ranked unique O*NET occupations for a user-entered job title.

    Canonical O*NET titles and close title/description matches are prioritized over
    incidental alternate-title collisions. similarity_score is a heuristic ranking score,
    not a calibrated probability.
    """
    query_norm = normalize_text(job_input)
    if not query_norm:
        return []

    index = _get_or_build_index(datasets)
    if not index.records:
        return []

    query_stem = _stem_phrase(query_norm)
    q_tokens = set(query_norm.split())
    q_stems = set(query_stem.split())

    # Gather candidate record indices via inverted token index (ignoring stopwords when possible)
    content_tokens = [t for t in (q_tokens | q_stems) if t not in _STOPWORDS]
    lookup_tokens = content_tokens if content_tokens else list(q_tokens | q_stems)

    hit_counts: Counter[int] = Counter()
    for tok in lookup_tokens:
        for rec_idx in index.token_to_indices.get(tok, ()):
            hit_counts[rec_idx] += 1

    # Always include matching canonical O*NET titles alongside top-120 alternate-title hits
    if hit_counts:
        canon_hits = {idx for idx in hit_counts if index.records[idx][5]}
        cand_indices = canon_hits | {idx for idx, _ in hit_counts.most_common(120)}
    else:
        all_norms = [r[3] for r in index.records]
        close = difflib.get_close_matches(query_norm, all_norms, n=25, cutoff=0.72)
        close_set = set(close)
        cand_indices = {i for i, r in enumerate(index.records) if r[3] in close_set}

    best_by_code: dict[str, OccupationCandidate] = {}

    for idx in cand_indices:
        code, title, alias, norm, stemmed, is_canon, src_count = index.records[idx]
        title_norm = normalize_text(title)
        title_stem = _stem_phrase(title_norm)
        t_stems = set(title_stem.split())

        # Canonical title similarity acts as tie-breaker so "Data Analyst" prefers
        # "Business Intelligence Analysts" / "Data Scientists" over "Bioinformatics Scientists"
        canon_tok_sim = _token_similarity(q_stems, t_stems)
        canon_seq_sim = difflib.SequenceMatcher(None, query_stem, title_stem).ratio()
        canon_bonus = 0.04 * (0.6 * canon_tok_sim + 0.4 * canon_seq_sim)
        src_bonus = min(0.015, 0.005 * src_count)

        if norm == query_norm or stemmed == query_stem:
            if is_canon:
                score = 1.0
                mtype = "Exact canonical match"
                expl = f"Matches canonical O*NET title '{title}'."
            else:
                score = min(0.985, 0.93 + canon_bonus + src_bonus)
                mtype = "Exact alternate title"
                expl = (
                    f"Exact alternate title '{alias}' for '{title}' "
                    f"({src_count} O*NET source(s))."
                )
        else:
            c_stems = set(stemmed.split())
            has_overlap = bool(q_stems & c_stems)
            tok_sim = _token_similarity(q_stems, c_stems)
            seq_sim = difflib.SequenceMatcher(None, query_stem, stemmed).ratio()
            if has_overlap:
                base = 0.55 * tok_sim + 0.45 * seq_sim
            elif seq_sim >= 0.75:
                base = 0.90 * seq_sim
            else:
                base = 0.45 * seq_sim

            if is_canon:
                base = min(0.97, base + 0.04)
            score = min(0.97, base + 0.5 * canon_bonus + 0.5 * src_bonus)
            if score < min_score:
                continue

            mtype = "Token + fuzzy match" if has_overlap else "Fuzzy match"
            expl = f"Matched '{alias}' under '{title}' (token/fuzzy similarity {base:.3f})."

        cand = OccupationCandidate(
            onet_code=code,
            onet_title=title,
            matched_alias=alias,
            similarity_score=round(float(score), 3),
            match_type=mtype,
            explanation=expl,
        )
        prev = best_by_code.get(code)
        if prev is None or cand.similarity_score > prev.similarity_score:
            best_by_code[code] = cand

    shortlist = sorted(
        best_by_code.values(),
        key=lambda c: (-c.similarity_score, c.onet_title),
    )[: max(top_n * 3, 8)]

    # Optional embedding re-ranking on the small shortlist (fast: <= 9 strings)
    if embedder is not None and len(shortlist) > 1 and shortlist[0].similarity_score < 1.0:
        try:
            texts = [job_input] + [
                f"{c.onet_title}. {index.canonical_map.get(c.onet_code, ('', ''))[1][:240]}"
                for c in shortlist
            ]
            embs = embedder.encode(
                texts, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False
            )
            q_emb = embs[0]
            reranked: list[OccupationCandidate] = []
            for i, cand in enumerate(shortlist):
                emb_sim = max(0.0, float(np.dot(q_emb, embs[i + 1])))
                combined = round(0.80 * cand.similarity_score + 0.20 * emb_sim, 3)
                reranked.append(
                    OccupationCandidate(
                        onet_code=cand.onet_code,
                        onet_title=cand.onet_title,
                        matched_alias=cand.matched_alias,
                        similarity_score=combined,
                        match_type=cand.match_type,
                        explanation=f"{cand.explanation} Semantic fit: {emb_sim:.2f}.",
                    )
                )
            shortlist = sorted(reranked, key=lambda c: (-c.similarity_score, c.onet_title))
        except Exception:
            pass

    return shortlist[:top_n]


def _summarize_candidate_evidence(
    datasets: ONETDatasets,
    candidates: list[OccupationCandidate],
) -> dict[str, dict[str, Any]]:
    """Build O*NET-grounded descriptions, sample tasks/tools, and cross-candidate distinctions."""
    if not candidates:
        return {}

    desc_map: dict[str, str] = {}
    if not datasets.occupation_data.empty:
        for _, row in datasets.occupation_data.iterrows():
            code = str(row.get("O*NET-SOC Code", "")).strip()
            if code:
                desc_map[code] = str(row.get("Description", "")).strip()

    tasks_map: dict[str, list[str]] = {}
    if not datasets.task_statements.empty:
        for c in candidates:
            sub = datasets.task_statements[
                datasets.task_statements["O*NET-SOC Code"].astype(str) == c.onet_code
            ]
            if not sub.empty and "Task" in sub.columns:
                tasks_map[c.onet_code] = [
                    str(t).strip() for t in sub["Task"].dropna().tolist() if str(t).strip()
                ][:3]

    tools_map: dict[str, list[str]] = {}
    if not datasets.software_skills.empty:
        for c in candidates:
            sub = datasets.software_skills[
                datasets.software_skills["O*NET-SOC Code"].astype(str) == c.onet_code
            ]
            if not sub.empty and "Workplace Example" in sub.columns:
                if "In Demand" in sub.columns:
                    sub = sub.sort_values(
                        by=["In Demand", "Hot Technology"]
                        if "Hot Technology" in sub.columns
                        else ["In Demand"],
                        ascending=False,
                    )
                tools_map[c.onet_code] = list(
                    dict.fromkeys(
                        str(x).strip()
                        for x in sub["Workplace Example"].dropna().tolist()
                        if str(x).strip()
                    )
                )[:4]

    # Identify distinguishing tokens per candidate relative to the other displayed candidates
    token_sets: dict[str, set[str]] = {}
    for c in candidates:
        raw_text = " ".join(
            [c.onet_title, desc_map.get(c.onet_code, "")]
            + tasks_map.get(c.onet_code, [])
            + tools_map.get(c.onet_code, [])
        )
        toks = {
            t for t in normalize_text(raw_text).split()
            if len(t) >= 4 and t not in _STOPWORDS
        }
        token_sets[c.onet_code] = toks

    evidence: dict[str, dict[str, Any]] = {}
    for c in candidates:
        desc = desc_map.get(c.onet_code, "")
        first_sentence = desc.split(".")[0].strip() + "." if desc else ""
        sample_tasks = tasks_map.get(c.onet_code, [])
        sample_tools = tools_map.get(c.onet_code, [])

        other_tokens = set().union(
            *(token_sets[o.onet_code] for o in candidates if o.onet_code != c.onet_code)
        ) if len(candidates) > 1 else set()
        unique_terms = [
            t for t in normalize_text(f"{c.onet_title} {first_sentence}").split()
            if t in (token_sets[c.onet_code] - other_tokens)
        ]
        unique_terms = list(dict.fromkeys(unique_terms))[:5]

        distinction_parts: list[str] = []
        if unique_terms:
            distinction_parts.append(f"Focuses on {', '.join(unique_terms)}")
        if sample_tools:
            distinction_parts.append(f"O*NET tools include {', '.join(sample_tools[:3])}")
        if sample_tasks:
            distinction_parts.append(f"e.g., \"{sample_tasks[0][:110].rstrip('.')}.\"")

        evidence[c.onet_code] = {
            "description": first_sentence or f"O*NET occupation {c.onet_title}.",
            "sample_tasks": sample_tasks[:2],
            "sample_tools": sample_tools[:3],
            "distinction": "; ".join(distinction_parts) if distinction_parts else first_sentence,
        }
    return evidence


def resolve_job_title(
    job_input: str,
    datasets: ONETDatasets,
    embedder: Any | None = None,
) -> dict[str, Any]:
    """
    Resolve a job title and return top-3 ranked candidates plus ambiguity/confirmation flags.
    """
    original = str(job_input or "").strip()
    if not normalize_text(original):
        return {
            "status": "invalid",
            "needs_confirmation": False,
            "input_title": original,
            "onet_title": None,
            "onet_code": None,
            "match_score": 0.0,
            "candidates": [],
        }

    candidates = rank_occupation_candidates(
        job_input=original,
        datasets=datasets,
        top_n=3,
        embedder=embedder,
    )

    if not candidates:
        return {
            "status": "generic",
            "needs_confirmation": False,
            "input_title": original,
            "onet_title": None,
            "onet_code": None,
            "match_score": 0.0,
            "candidates": [],
        }

    top = candidates[0]
    stemmed_tokens = _stem_phrase(normalize_text(original)).split()
    close_second = (
        len(candidates) > 1
        and (top.similarity_score - candidates[1].similarity_score) <= 0.03
        and top.similarity_score < 0.995
    )
    shared_alternate = (
        top.match_type == "Exact alternate title"
        and len(candidates) > 1
        and candidates[1].similarity_score >= 0.90
    )
    broad_non_canonical = (
        len(stemmed_tokens) <= 2
        and top.match_type != "Exact canonical match"
        and len(candidates) > 1
        and (len(stemmed_tokens) == 1 or candidates[1].similarity_score >= 0.75)
    )
    needs_confirmation = (
        close_second
        or shared_alternate
        or broad_non_canonical
        or top.similarity_score < 0.85
    )
    status = "ambiguous" if needs_confirmation else "matched"
    evidence_map = _summarize_candidate_evidence(datasets, candidates)

    return {
        "status": status,
        "needs_confirmation": needs_confirmation,
        "input_title": original,
        "onet_title": top.onet_title,
        "onet_code": top.onet_code,
        "match_score": top.similarity_score,
        "candidates": [
            {
                "onet_code": c.onet_code,
                "onet_title": c.onet_title,
                "matched_alias": c.matched_alias,
                "similarity_score": c.similarity_score,
                "match_type": c.match_type,
                "explanation": c.explanation,
                "description": evidence_map.get(c.onet_code, {}).get("description", ""),
                "sample_tasks": evidence_map.get(c.onet_code, {}).get("sample_tasks", []),
                "sample_tools": evidence_map.get(c.onet_code, {}).get("sample_tools", []),
                "distinction": evidence_map.get(c.onet_code, {}).get("distinction", ""),
            }
            for c in candidates
        ],
    }
