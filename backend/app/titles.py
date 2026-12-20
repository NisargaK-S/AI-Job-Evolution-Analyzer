"""Autocomplete over O*NET occupation titles and their alternate job titles.

The engine's matcher resolves a COMPLETE job title ("Plumber" -> Plumbers, Pipefitters, ...). Fed a half-typed word
("plum") it falls back to fuzzy guesses ("PLM" -> Marketing Managers). So autocomplete is a separate, plain text
search that reads the engine's already-loaded title tables (read-only) and never calls the engine itself:
instant, and independent of any running analysis.

Ranking (best first), one result per occupation:
  0  the occupation title starts with the text
  1  an alternate title starts with the text
  2  a word inside the occupation title / alternate title starts with the text
  3  the text appears somewhere inside a title
Within a rank, shorter titles first (closer to what was typed), then alphabetical."""
import re
from dataclasses import dataclass

import pandas as pd

from .schemas import Candidate

CODE_COL, OCC_TITLE_COL, ALIAS_COL = "O*NET-SOC Code", "Title", "Job Title"   # engine column names
MATCH_TYPES = {0: "Occupation title starts with", 1: "Alternate title starts with",
               2: "Word starts with", 3: "Contains"}
_NON_WORD = re.compile(r"[^a-z0-9]+")


def normalize(s: str) -> str:
    return _NON_WORD.sub(" ", s.lower()).strip()


@dataclass(frozen=True)
class _Entry:
    norm: str          # normalized text searched
    text: str          # original text shown
    code: str
    is_occupation: bool


class TitleIndex:
    def __init__(self, occupations: pd.DataFrame, aliases: pd.DataFrame):
        self._occ_title: dict[str, str] = {}
        entries: list[_Entry] = []
        for code, title in zip(occupations[CODE_COL], occupations[OCC_TITLE_COL]):
            code, title = str(code), str(title)
            self._occ_title[code] = title
            entries.append(_Entry(normalize(title), title, code, True))
        seen: set[tuple[str, str]] = set()
        for code, alias in zip(aliases[CODE_COL], aliases[ALIAS_COL]):
            code, alias = str(code), str(alias)
            n = normalize(alias)
            if not n or (n, code) in seen:
                continue
            seen.add((n, code))
            entries.append(_Entry(n, alias, code, False))
        self._entries = entries

    def __len__(self) -> int:
        return len(self._entries)

    @staticmethod
    def _rank(e: _Entry, q: str) -> int | None:
        if e.norm.startswith(q):
            return 0 if e.is_occupation else 1
        if (" " + e.norm).find(" " + q) != -1:
            return 2
        if q in e.norm:
            return 3
        return None

    def search(self, text: str, limit: int = 5) -> list[Candidate]:
        q = normalize(text)
        if len(q) < 2:
            return []
        best: dict[str, tuple[tuple[int, int, str], _Entry]] = {}
        for e in self._entries:
            r = self._rank(e, q)
            if r is None:
                continue
            key = (r, len(e.norm), e.norm)
            cur = best.get(e.code)
            if cur is None or key < cur[0]:
                best[e.code] = (key, e)
        out = []
        for key, e in sorted(best.values(), key=lambda kv: kv[0])[:limit]:
            rank = key[0]
            occ_title = self._occ_title.get(e.code, e.text)
            via_alias = not e.is_occupation
            out.append(Candidate(
                onet_code=e.code, onet_title=occ_title,
                matched_alias=e.text if via_alias else None,
                similarity_score=None, match_type=MATCH_TYPES[rank],
                explanation=(f"'{e.text}' is an alternate title for '{occ_title}'." if via_alias
                             else f"Occupation title '{occ_title}'."),
            ))
        return out
