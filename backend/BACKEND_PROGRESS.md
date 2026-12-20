# Backend progress

Last updated: 2026-12-20. Branch: `feat/backend-skeleton`. Backend tests: **93 passing** (`python -m pytest -q` inside `backend/`).

## Done

| Phase | What exists |
|---|---|
| 0 Setup | Engine runs locally. `HF_HUB_OFFLINE=1` avoids the slow Hugging Face check. |
| 1 Understand the engine | `scripts/dump_samples.py` and `samples/` record the real columns; `api_samples/` has 4 example responses. |
| 2 Contract | v1 contract in `app/schemas.py` and `openapi.json`: match step, confirm flow, warnings, error format. Frontend team informed of every change. |
| 3 API | `/v1/health`, `/v1/match`, `/v1/analyze`, `/v1/titles`. Engine loads in the background. Verified live on the real engine. |
| 4 Trained model | The engine runs the trained Eloundou model itself. The API maps `score_source`: `overall.source` is `model`, `engine_fallback` or `engine`. `modelScore`, `engineScore` and `modelTypicalError` (read from the model's `metrics.json`) are returned. `modelLoaded` reads the engine's real state. |
| Autocomplete | `/v1/titles` is a prefix / word / substring search over O*NET titles (`app/titles.py`). "plum" returns Plumbers. |
| 5 Security and reliability | CORS allow-list, no stack traces, file paths or raw startup errors in responses, key only in `.env`, warm-up and readiness, rate limiting (429 `RATE_LIMITED`), logs without user input. |
| Groq | Working. The engine's default model was retired, so `GROQ_MODEL=openai/gpt-oss-120b` is set in `.env`. `evidence.signalMode` is `LLM`. |
| Bands | Model cut-offs (16 / 41.2) confirmed against the model's training target (`human_rating_beta` x 100). See `CALIBRATION.md`. |
| Warnings | `MODEL_ENGINE_DISAGREE` is off by default (`DISAGREE_POINTS=0`) and has neutral wording when enabled. `INSUFFICIENT_INPUT` returns `score: null`. |
| Official title | For a confirmed code, `occupation.onetTitle` is the official O*NET title (for example "Chefs and Head Cooks"); `inputTitle` keeps what the user typed. |
| 6 Tests | Groq down, forced custom role, rate limit, concurrent requests, no user input in logs, autocomplete ranking, model mapping, readiness (idle / loading / ready / failed), no path leaks. |
| 8 Docs | `README.md` (run, env vars, error codes, design notes), `CALIBRATION.md`. |

## Live check on the real engine (10 jobs, Groq on)

| Job | Model score | Task score | Band |
|---|---|---|---|
| Plumber | 2.47 | 38.7 to 41.6 | low |
| Chef | 23.8 | 45.2 | moderate |
| Truck Driver | 26.3 | 60.8 | moderate |
| Teacher | 46.1 | 45.1 | high |
| Accountant | 51.7 | 63.6 | high |
| Customer Service Rep. | 54.2 | 62.5 | high |
| Software Developers | 57.94 | 49.9 to 58.5 | high |
| Data Analyst | 64.4 | 57.9 | high |

The model score is identical across repeated runs; the task score varies a little between runs. A nonsense title (`asdfgh`) returns `score: null` with `NO_ONET_MATCH` and `INSUFFICIENT_INPUT`.

## Not done

1. **Test for the official-title lookup** (confirmed code returns the official title, `inputTitle` stays as typed).
2. **Docker and hosting** (Phase 7): Dockerfile with the O*NET data, RAG index and model cache, `HF_HUB_OFFLINE=1`; a host with enough RAM; `ALLOWED_ORIGINS` set to the Vercel URL; `TRUST_PROXY=1` behind a proxy; cold-start plan.
3. **Demo prep**: warm up the server beforehand, keep a backup recording or local copy, and time the Plumber analysis for the frontend loading screen (about 45 s with Groq).
4. Optional: caching repeated job titles; a worker process for hard timeouts.

## Known limits

- `overall.score` comes from the trained model and depends only on the occupation, not on the user's description. The description affects the task-level score only.
- The task-level score (`engineScore`) ranks jobs less reliably than the model (for example Truck Driver scores above Software Developers) and varies between runs. Show it as a task breakdown, not as a second opinion on the headline.
- Typical model error is about 7.7 points on held-out occupations. The score estimates agreement with the 2023 Eloundou human ratings; it is not a forecast.
- Engine bands (30 / 37.5) were not recomputed with Groq scores. They only apply when the model cannot score a matched occupation.
- The low-match flag catches about 20% of wrong matches, so the confirm-occupation step is the real safeguard.
- Rate limit counters are in memory and per process.
- uvicorn's access log shows the `/v1/titles?q=` text; run with `--no-access-log` in production.