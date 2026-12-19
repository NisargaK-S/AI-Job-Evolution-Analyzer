"""Hook for the trained exposure model (Phase 4). The model itself is NOT in this repo yet.

The teammate's loader just has to satisfy ExposureScorer. The service then reports overall.source = "model" when it
returns a prediction, and "engine_fallback" (plus a MODEL_FALLBACK warning) when it raises ModelUnavailable."""
from dataclasses import dataclass
from typing import Protocol

# Reason codes a scorer should use when it cannot give a trustworthy prediction.
MODEL_NOT_LOADED = "MODEL_NOT_LOADED"
TEXT_TOO_SHORT = "TEXT_TOO_SHORT"
OUT_OF_DISTRIBUTION = "OUT_OF_DISTRIBUTION"
MODEL_ERROR = "MODEL_ERROR"


@dataclass(frozen=True)
class ModelPrediction:
    score: float                      # 0-100 exposure estimate for the occupation


class ModelUnavailable(Exception):
    """The model cannot give a trustworthy prediction for this input; the engine score is used instead."""

    def __init__(self, reason: str, message: str = ""):
        super().__init__(message or reason)
        self.reason, self.message = reason, message or reason


class ExposureScorer(Protocol):
    @property
    def loaded(self) -> bool: ...

    def predict(self, *, onet_code: str | None, title: str, text: str) -> ModelPrediction:
        """Raise ModelUnavailable(TEXT_TOO_SHORT | OUT_OF_DISTRIBUTION | ...) when the prediction should not be used."""
        ...
