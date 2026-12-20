"""Writes backend/openapi.json (the machine-readable contract). Frontend can generate TypeScript types from it:
   npx openapi-typescript backend/openapi.json -o src/lib/api-types.ts
Does not load the engine."""
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from app.main import create_app  # noqa: E402
from app.service import EngineService  # noqa: E402
from app.settings import get_settings  # noqa: E402

app = create_app(EngineService(get_settings(), pipeline=object()))   # pipeline never used here
(BACKEND / "openapi.json").write_text(json.dumps(app.openapi(), indent=2), encoding="utf-8")
print("wrote openapi.json")
