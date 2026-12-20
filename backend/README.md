# AI Job Evolution Analyzer: backend API

A FastAPI wrapper around the analysis engine (`src/ai_job_analyzer`). It does not change any scoring, evidence or RAG
logic: it calls `JobEvolutionPipeline` and converts the result into a stable JSON contract (v1, camelCase).

## Run locally

From the repo root (the engine's own `requirements.txt` must be installed too):

```powershell
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt            # engine
pip install -r backend\requirements.txt    # API
cd backend
copy .env.example .env                     # edit if needed; .env is gitignored
$env:HF_HUB_OFFLINE="1"                    # skip the Hugging Face network check (model must already be cached)
uvicorn app.main:app --port 8000           # do not use --reload: it would load the engine twice
```

Open http://localhost:8000/docs. The engine loads in a background thread, so the server answers straight away:

| `/v1/health` status | Meaning |
|---|---|
| `idle` / `loading` | Starting. First start with no saved RAG index takes about 6 to 7 minutes on a laptop, later starts about 1 to 2. |
| `ready` | Serving. `modelLoaded` is `false` until a trained model is plugged in. |
| `failed` | Startup crashed. The reason is in `error`. |

Quick check once ready:
`GET /v1/titles?q=plum` returns Plumbers, and `POST /v1/analyze {"jobTitle":"Plumber","confirmedOnetCode":"47-2152.00"}`
returns `overall.score` 28.17 (offline scoring).

Tests (fast, no engine needed, they use a fake pipeline built from real column names): `python -m pytest -q` **from inside `backend/`**.
Running pytest from the repo root runs the engine's own tests instead.

## Endpoints

| Method and path | Purpose |
|---|---|
| `GET /v1/health` | Readiness: `status`, `engineReady`, `modelLoaded`, `error`, `initTimingsS`. Never rate limited. |
| `GET /v1/titles?q=` | Autocomplete (min 2 characters, up to 5 suggestions). Prefix, then word-start, then substring search over O*NET occupation titles and alternate titles, one result per occupation. Reads the engine's loaded tables, never calls the engine, so it answers instantly even during an analysis. Returns an empty list while the engine is still loading. |
| `POST /v1/match` | Job title to the top candidate occupations (`resolution.status`: matched, ambiguous or generic). The UI shows these so the user can confirm one. |
| `POST /v1/analyze` | Full analysis. Send `jobTitle`, optional `description`, `skills`, then `confirmedOnetCode` (+ `confirmedOnetTitle`) **or** `forceCustom: true`. |

The machine-readable contract is `openapi.json` (regenerate with `python scripts/export_openapi.py`). Frontend types:
`npx openapi-typescript backend/openapi.json -o src/lib/api-types.ts`. Sample responses are in `api_samples/`.

## Errors

Every error has the same shape: `{"error": {"code": "...", "message": "..."}}`. No stack traces, paths or user input
are ever returned.

| HTTP | `code` | When | What the UI should do |
|---|---|---|---|
| 422 | `INVALID_INPUT` | Bad or missing fields, lengths exceeded | Show the message next to the field |
| 429 | `RATE_LIMITED` | Too many requests from this client. `Retry-After` header gives seconds. | Disable the button and show a countdown |
| 503 | `ENGINE_NOT_READY` | Engine still loading, or failed | Show "warming up", poll `/v1/health` |
| 503 | `BUSY` | An analysis is running and the queue is full (see Concurrency) | "Busy, try again in a few seconds" with a retry button |
| 504 | `TIMEOUT` | Analysis exceeded `ANALYZE_TIMEOUT_S` | Offer retry |
| 500 | `INTERNAL` | Unexpected error (details only in the server log) | Generic error with retry |
| 404 | `NOT_FOUND` | Unknown path | n/a |

## Warnings in a response

`warnings[]` has `code`, `severity` (info, medium, high) and `message`. Codes: `NO_ONET_MATCH`, `LOW_CONFIDENCE_MATCH`,
`MATCH_NOT_CONFIRMED`, `HEURISTIC_SCORING` (no LLM, offline scoring), `INSUFFICIENT_EVIDENCE_TASKS`, `INCOMPLETE_EVIDENCE`,
`ESTIMATED_TASKS`, `MODEL_FALLBACK`, `MODEL_ENGINE_DISAGREE`. `overall.source` is `engine`, `model` or `engine_fallback`. `modelTypicalError` (about 7.7 points) is the model's typical error on held-out occupations, read from its `metrics.json`; it is null unless `modelScore` is set.

## Environment variables (`.env`, see `.env.example`)

| Variable | Default | Meaning |
|---|---|---|
| `ALLOWED_ORIGINS` | `http://localhost:3000` | CORS origins, comma separated. Add the Vercel URL when deploying. |
| `HF_OFFLINE` | `1` | Sets `HF_HUB_OFFLINE=1` (no network check). Use `0` on a fresh machine that has not downloaded the model yet. |
| `WARMUP` | `1` | Run one analysis at startup so the first real request is fast. |
| `ANALYZE_TIMEOUT_S` | `180` | Deadline for one analysis. |
| `MAX_PENDING` | `2` | Analyses admitted at once (1 running + queued). More get 503 `BUSY`. |
| `DISAGREE_POINTS` | `0` (off) | If above 0, a model-vs-task-score gap of at least this many points adds an informational `MODEL_ENGINE_DISAGREE` note. Off by default: the two scores measure different things, so a gap is normal. |
| `RATE_LIMIT_HEAVY` | `10` | Requests per minute per client for `/v1/match` and `/v1/analyze` (shared). `0` = off. |
| `RATE_LIMIT_TITLES` | `120` | Requests per minute per client for `/v1/titles`. `0` = off. |
| `TRUST_PROXY` | `0` | `1` = identify clients by the first `X-Forwarded-For` entry. Set it **only** behind a proxy you control, otherwise clients can fake the header. |
| `ENGINE_ROOT` | repo root | Folder containing `src/ai_job_analyzer` and the data files. |
| `GROQ_API_KEY` | unset | Read by the engine. Without it the engine uses its offline heuristic (`HEURISTIC_SCORING` warning). Never commit it. |

## Design notes

- **Concurrency** (`app/runner.py`): one engine worker; at most `MAX_PENDING` jobs admitted. A queued job whose request timed
  out or disconnected never starts. A call already running inside the engine cannot be interrupted from Python, so it
  finishes and holds its slot until then. A hard kill would need a worker process (not done).
- **Rate limiting** (`app/ratelimit.py`): in-memory sliding window per client. It is per process, so with several
  workers the limit is multiplied. The client identifier is never logged. Restarting the server resets the counters.
- **Bands** (`app/band_thresholds.json`, `CALIBRATION.md`): data-derived terciles, relative to other occupations and
  not a risk level. Engine bands are provisional until recomputed with a Groq key
  (`python scripts/calibrate_thresholds.py`).
- **Trained model.** The updated engine runs the Eloundou ML model itself and reports which score it used in
  `metadata.score_source`: `ml_model` (then `overall.source` = `model`, `overall.score` = `modelScore`, and `engineScore` is the
  task-based score), `task_based_fallback` (`engine_fallback` + `MODEL_FALLBACK` warning with the engine's reason) or
  `unavailable` (no score, `INSUFFICIENT_INPUT` warning). `modelLoaded` becomes true once the engine has produced a model score
  (the start-up warm-up counts). `app/ml.py` is a legacy hook for engines that do not report `score_source`.
- **Health errors**: `/v1/health` shows only the exception type when startup fails (for example `FileNotFoundError (see the server log)`); the full message, which can contain file paths, is in the uvicorn terminal.
- **Logs**: the app's own loggers never log job titles, descriptions, skills or client addresses (covered by a test).
  Caveat: uvicorn's access log prints the request URL, and `/v1/titles?q=...` carries the typed text.
  Run uvicorn with `--no-access-log` in production if that matters.

## Deploying (outline)

Docker image with the O*NET data, the saved RAG index and the model cache, `HF_HUB_OFFLINE=1`, a host with enough RAM
(the engine plus MiniLM need several GB). Set `ALLOWED_ORIGINS` to the frontend URL, `TRUST_PROXY=1` if the host puts a
proxy in front, and `GROQ_API_KEY` as a host secret. Free hosts that sleep will have a long cold start (minutes), so
poll `/v1/health` and show a loading state. Not built yet.
