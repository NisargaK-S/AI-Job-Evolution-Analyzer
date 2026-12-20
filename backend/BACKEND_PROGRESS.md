# Backend progress

Last updated: 2026-12-19. Branch: `feat/backend-skeleton`. Backend tests: **64 passing** (`python -m pytest -q` inside `backend/`).

## Done

| Phase | What exists |
|---|---|
| 0 Setup | Engine runs locally (44 engine tests pass). `HF_HUB_OFFLINE=1` avoids the slow Hugging Face check. |
| 1 Understand the engine | `scripts/dump_samples.py` and `samples/` record the real columns; `api_samples/` has 4 example responses. |
| 2 Contract | v1 contract in `app/schemas.py` and `openapi.json`: match step, confirm flow, warnings, error format. |
| 3 API | `/v1/health`, `/v1/match`, `/v1/analyze`, `/v1/titles`. Engine loads in the background. Verified live on the real engine: Plumber gives 28.17, source `engine`, band `low`. |
| Review fixes | Honest `overall.source` and `modelLoaded`; no `os.chdir`; bounded runner (`app/runner.py`); data-derived bands (`CALIBRATION.md`). |
| 5 Security and reliability | CORS allow-list, no stack traces or paths in errors, key only in `.env`, warm-up and readiness, **rate limiting (429 `RATE_LIMITED`)**, **logs without user input**. |
| 6 Tests | Added: Groq down (offline fallback), forced custom role, rate limit, concurrent requests, no user input in logs, autocomplete ranking. |
| Autocomplete | `/v1/titles` is now a prefix / word / substring search over O*NET titles (`app/titles.py`). "plum" returns Plumbers (it used to return "PLM -> Marketing Managers"). |
| 8 Docs | `README.md` (run, env vars, error codes, design notes). |

## Not done

1. **Live check of the new code** on your machine: `/v1/titles?q=plum` against the real engine. The index reads
   `pipeline.datasets.occupation_data` (`O*NET-SOC Code`, `Title`) and `pipeline.datasets.job_titles` (`O*NET-SOC Code`,
   `Job Title`), the column names `calibrate_thresholds.py` already uses. The tests use fakes with those names.
2. **Groq key and 10 real jobs**, then rerun `scripts/calibrate_thresholds.py` (engine bands are provisional, from offline scores).
3. **Trained model** (Phase 4): the engine now runs it itself; the API maps `score_source` (done, tests added). Still to do:
   recompute both band cut-offs (task-based scores are now LLM scores, the old 30 / 37.5 came from offline scores), check the
   model's metrics and training target against the 16 / 41.2 cut-offs, and decide whether `model` or `task_based` is the headline.
4. **Real end-to-end run** of the 10 jobs against the Gradio demo.
5. **Frontend hand-off**: tell them about `RATE_LIMITED` (429, `Retry-After`) and that `/v1/titles` no longer returns the BUSY empty list.
6. **Docker and hosting** (Phase 7), last.
7. Optional: caching repeated job titles; a worker process for hard timeouts.

## Known limits

- Engine scores are offline heuristics until a Groq key is set; 219 occupations tie at exactly 25.
- The low-match flag catches about 20% of wrong matches, so the confirm-occupation step is the real safeguard.
- Rate limit counters are in memory and per process.
- uvicorn's access log shows the `/v1/titles?q=` text.
