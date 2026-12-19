"""Turns the RAW engine samples (backend/samples/*.json from dump_samples.py) into API-shaped samples
(backend/api_samples/*.json). Runs instantly: it does NOT load the engine. Give api_samples to the frontend team."""
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from app.service import build_analyze_response  # noqa: E402

SRC, OUT = BACKEND / "samples", BACKEND / "api_samples"
OUT.mkdir(exist_ok=True)
for f in sorted(SRC.glob("*.json")):
    raw = json.load(open(f, encoding="utf-8"))
    resp = build_analyze_response(raw)
    (OUT / f.name).write_text(json.dumps(resp.model_dump(by_alias=True, mode="json"), indent=2), encoding="utf-8")
    print("wrote", (OUT / f.name).relative_to(BACKEND), "| warnings:", [w.code for w in resp.warnings])
