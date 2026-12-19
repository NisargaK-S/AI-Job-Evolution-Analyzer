"""Score bands and the low-match cutoff, read from band_thresholds.json (data-derived, see CALIBRATION.md).

Engine scores and model scores live on different distributions, so each source has its own cut-offs.
A band is a relative label (lower / middle / upper third of occupations), not a risk verdict."""
import json
from functools import lru_cache
from pathlib import Path

_PATH = Path(__file__).with_name("band_thresholds.json")


@lru_cache
def _cfg() -> dict:
    return json.loads(_PATH.read_text(encoding="utf-8"))


def band_for(score: float | None, source: str, match_status: str | None) -> str | None:
    """low | moderate | high, or None when there is no score or the match is only a generic estimate."""
    if score is None or match_status == "generic":
        return None
    cfg = _cfg()["bands"]["model" if source == "model" else "engine"]
    return "low" if score < cfg["low_below"] else "high" if score >= cfg["high_from"] else "moderate"


def low_match_cutoff() -> float:
    return float(_cfg()["match"]["low_confidence_below"])
