# AI Job Evolution Analyzer

AI Job Evolution Analyzer is a Python and Gradio application that evaluates how artificial intelligence may affect an occupation at the **task level** rather than treating an entire job as binary "safe" or "replaced."

Given a job role (plus an optional job description and comma-separated current skills), the system resolves the role against O\*NET occupations with explicit ambiguity confirmation, evaluates individual work tasks using deterministic Python scoring (with optional Groq LLM assistance or offline 7-dimension contextual heuristics), discloses O\*NET rating coverage and task provenance, identifies skill gaps across the full occupation catalogue, recommends prioritized learning resources, and suggests similarity-based adjacent O\*NET careers.

---

## 1. Problem Statement & Motivation

Generic "AI will replace job X" headlines ignore that occupations are bundles of distinct tasks—some involving structured digital data processing, others requiring physical execution, strategic judgment, instruction, or interpersonal coordination. Job seekers, educators, and career transitioners need:

1. **Task-level granularity** grounded in official occupational data (O\*NET) rather than broad guesses.
2. **Transparent evidence provenance** that distinguishes official O\*NET records from AI-generated supplementary tasks, offline heuristic classifications, and unrated inferred competencies.
3. **Actionable skill-gap and learning guidance** separated into technical software, knowledge areas, and core competencies without conflating missing source data with missing user ability.

---

## 2. Key Features

- **Ranked Top-3 O\*NET Occupation Matching & Confirmation:** Combines normalized exact, stemmed, token, fuzzy, and optional `all-MiniLM-L6-v2` embedding similarity with O\*NET-grounded candidate comparisons, mandatory confirmation (`needs_confirmation`) for broad/ambiguous titles, stale-selection protection, and an explicit custom-occupation path.
- **Deterministic Task-Level Scoring & Strict Missing-Value Policy:** Computes `Exposure Score` (`0–100`), `Automation Potential` (`1–5`), and `Human Dependency` (`1–5`) in Python; preserves `NaN` (`Insufficient evidence`) when signals are missing rather than substituting neutral `3.0` values.
- **7-Dimension Contextual Offline Classifier & Optional Groq LLM:** Works fully offline using a context-aware 7-dimension classifier (`digital`, `physical`, `judgment`, `communication`, `administration`, `measurement`, `research`) mapped to `25.0 / 50.0 / 70.0` rubric tiers, or uses Groq (`llama-3.3-70b-versatile`) with `temperature=0.0`, Pydantic validation, retries, and SQLite prompt caching when `GROQ_API_KEY` is set.
- **Separated Evidence & Score Integrity Disclosures:** Independently tracks **Classification Coverage** (`pct_included`), **O\*NET Rating Coverage** (`pct_official_rated`), **Task Provenance** (Official O\*NET vs AI-Generated Supplementary vs Offline Template), **Official-only vs Blended Score**, and **RAG Retrieval vs Actual Usage**.
- **Persistent Full-Corpus RAG:** Indexes O\*NET occupation descriptions, tasks, and software across 1,016 occupations in FAISS (`IndexFlatIP`, `min_score=0.30`) with strict `onet_code` filtering and metadata-only fallback.
- **Full-Catalogue Skill-Gap Analysis:** Separates `Technical Skills & Software`, `Knowledge Areas`, `Core & Transferable Competencies`, and `Inferred Competency` (task-derived, not O\*NET rated); prevents bare-alias and generic-noun false `Have` matches; corroborates software against all O\*NET tasks for the occupation.
- **Prioritized Learning Resources & Similarity-Based Career Paths:** Ranks `Missing` supported technical/knowledge gaps ahead of `Unclassified` software associations; generates targeted platform search links (and optional Tavily API results); recommends adjacent O\*NET occupations by profile similarity.

---

## 3. How a User Analyzes a Job Role

1. **Enter a Job Role:** Type any job title (e.g., `Data Analyst`, `Plumber`, `Engineering Teachers, Postsecondary`, or an emerging role like `AI Automation Engineer`).
2. **Confirm O\*NET Occupation (or Custom):** Click **Find Matching O\*NET Occupations** (or click **Analyze Job** directly). Broad or ambiguous titles present up to 3 O\*NET candidates with grounded work descriptions and distinguishing focus, plus a custom-occupation option.
3. **Add Optional Context:** Optionally paste a **Job Description** and comma-separated **Your Current Skills** (e.g., `Excel, SQL, Python, Power BI, Statistics, Data Visualization`).
4. **Review the Consolidated Report:** Inspect Job-Level AI Exposure, Evidence & Score Integrity, Task Analysis, Skill-Gap Analysis, Learning Resources (or Suggested Learning Areas if no skills were supplied), and Related Career Paths. Edit skills or change the role at any time to rerun cleanly.

---

## 4. Occupation Matching & Ambiguity Confirmation

- **Ranking:** [`src/ai_job_analyzer/matcher.py`](src/ai_job_analyzer/matcher.py) indexes canonical titles (`data/occupation_data.csv`) and alternate/reported titles (`data/job_titles.csv`), scoring exact canonical matches (`1.0`), exact alternate titles, stemmed token overlap + `difflib` sequence similarity, and optional `all-MiniLM-L6-v2` shortlist re-ranking.
- **Confirmation Gate:** `resolve_job_title()` flags `needs_confirmation=True` when top candidates are close (`<= 0.03`), share an alternate title, represent broad `<= 2`-token non-canonical queries with multiple plausible matches (e.g., `Data Analyst` → `Data Scientists 15-2051.00` vs `Business Intelligence Analysts 15-2051.01`), or fall below `0.85`.
- **State Safety:** Changing the job role input clears `candidate_state` in `app.py` so stale candidate selections are never reused for a new role.
- **Custom Roles:** Selecting `"None of these — analyze as a custom occupation"` (or `force_custom=True`) runs analysis without fabricating an O\*NET code.

---

## 5. O*NET Data Sources & Provenance

| File | Version | Rows / Coverage | Purpose |
| :--- | :---: | :--- | :--- |
| `data/occupation_data.csv` | O\*NET 31.0 | 1,016 occupations | Canonical O\*NET-SOC codes, titles, descriptions |
| `data/job_titles.csv` | O\*NET 31.0 | 54,269 alternate titles | Reported/alternate job titles mapped to O\*NET-SOC codes |
| `data/task_statements.csv` | O\*NET 31.0 | 18,838 tasks (923 occs) | Official occupation task statements |
| `data/task_ratings.csv` | O\*NET 31.0 | 165,780 ratings (911 occs) | Task Importance (`IM`), Relevance (`RT`), Frequency (`FT`) |
| `data/software_skills.csv` | O\*NET 31.0 | 31,821 rows (923 occs) | Workplace technology examples (`Hot Technology`, `In Demand`) |
| `data/Knowledge.txt` | O\*NET 31.0 | 60,060 rows (910 occs) | Empirical Knowledge `IM`/`LV` ratings |
| `data/Skills.txt` | O\*NET 30.1 | 62,580 rows (894 occs) | Empirical Skills `IM`/`LV` ratings (O\*NET 31.0 replaced `Skills.txt` with `Essential Skills.txt` without `IM` ratings; all 894 codes match 31.0 `occupation_data.csv` with 0 orphaned codes) |

**Coverage gaps in source tables:** `122` occupations lack `Skills.txt` (30.1), `106` lack `Knowledge.txt` (31.0), `93` lack `task_statements.csv`, and `105` lack `task_ratings.csv` (including `12` occupations that have task statements but 0 task ratings, such as `13-2051.00` Financial and Investment Analysts and `11-1031.00` Legislators).

---

## 6. Task-Level AI Exposure Scoring

Python owns all numerical calculations and schema validation in [`src/ai_job_analyzer/scoring.py`](src/ai_job_analyzer/scoring.py):

- **Exposure Formula:** For tasks with valid finite inputs $T, M, J \in [1, 5]$:
  $$\text{Exposure Score} = 25 \times \big[0.5(T - 1) + 0.3(M - 1) + 0.2(5 - J)\big] \in [0.0, 100.0]$$
  where $T$ = `tool_coverage` (`Automation_Potential`), $M$ = `trend_momentum`, and $J$ = `judgment_reliance` (`Human_Dependency`).
- **Task Classification:**
  - `Highly Automatable`: $T \ge 4.0$ and $J \le 2.0$
  - `Human-dependent`: $J \ge 4.0$
  - `AI-augmented`: all other valid combinations
  - `Insufficient evidence`: $T$, $M$, or $J$ is missing/`NaN` (excluded from aggregate scoring)
- **Occupation Aggregation & Score Composition:**
  - Uses O\*NET `Importance`-weighted mean across valid tasks when positive `Importance` ratings exist, falling back to equal-weight mean when ratings are missing.
  - `compute_score_breakdown()` separately reports `official_only_score` (official O\*NET tasks only, `None` when none exist) and `blended_score` (`score_composition`: `official_only`, `blended`, `supplementary_only`, or `unavailable`).
  - Exposure scores are **task-level heuristic estimates**, not probabilities or predictions of job replacement.

---

## 7. Deterministic Offline Classification & Optional Groq LLM

- **Offline Deterministic Classifier ([`src/ai_job_analyzer/task_analysis.py`](src/ai_job_analyzer/task_analysis.py)):**
  - Evaluates tasks across 7 contextual evidence dimensions: `digital`, `physical`, `judgment`, `communication`, `administration`, `measurement`, and `research`.
  - Uses action-and-context regex rules (preventing false positives from bare nouns like `pipe`, `plumbing`, `construction`, `dashboards`, `stakeholders`, `students`, or subordinate helper clauses like `"Direct helpers engaged in pipe cutting..."`, wet-lab procedures, or `"data-driven"` / `"clean and manipulate raw data"`).
  - Maps recognized evidence to the 3 documented fallback tiers (`25.0`, `50.0`, `70.0`), or returns `None` signals (`Insufficient evidence`) when no activity cues are recognized.
- **Optional Groq LLM Integration ([`src/ai_job_analyzer/llm_client.py`](src/ai_job_analyzer/llm_client.py)):**
  - Configured via `GROQ_API_KEY` and `GROQ_MODEL` (default `llama-3.3-70b-versatile`, `temperature=0.0`, `30.0s` timeout, JSON mode, Pydantic `TaskSignalsResponse` / `TaskListResponse` validation, fast-fail on auth/4xx errors, exponential-backoff retries on transient errors, and SHA-256 SQLite prompt caching).
  - When O\*NET has 0 official tasks for a role, the LLM (if configured) can propose supplementary tasks labeled `AI-Generated Supplementary Task (Requires Validation)`; otherwise deterministic offline templates (`Offline Template Task`) are used. Official O\*NET tasks are never duplicated or replaced.

---

## 8. Sentence Transformers & FAISS-Based RAG

- **Embeddings & Index ([`src/ai_job_analyzer/rag.py`](src/ai_job_analyzer/rag.py)):** Uses `all-MiniLM-L6-v2` (configurable via `EMBEDDING_MODEL`) and FAISS `IndexFlatIP` (`min_score=0.30`) across occupation descriptions, task statements, and software summaries, strictly filtered by `onet_code` (with metadata-only fallback if FAISS or the embedder is unavailable).
- **Pipeline Flow & Honest Usage Tracking:** `ONETRagStore.retrieve()` runs before `build_role_tasks()` so retrieved context is available to LLM-based supplementary task generation and LLM-based task scoring. `metadata["rag_usage"]` distinguishes retrieval from actual usage (`rag_available`, `rag_mode`, `metadata_only_fallback`, `rag_docs_retrieved`, `rag_used_for_supplementation`, `rag_used_for_classification`). Offline heuristic classification does not claim RAG usage and retrieved text never overrides deterministic scoring rules.

---

## 9. Skill-Gap Analysis, Learning Resources & Career Paths

- **Skill-Gap Analysis ([`src/ai_job_analyzer/skills.py`](src/ai_job_analyzer/skills.py)):**
  - Separates `Technical Skills & Software` (`software_skills.csv`), `Knowledge Areas` (`Knowledge.txt`), `Core & Transferable Competencies` (`Skills.txt`), and `Inferred Competency` (task-derived when official Skills/Knowledge are missing, `Unclassified` priority, `not O*NET rated`).
  - Matches comma/semicolon/newline-separated `current_skills` against the full occupation catalogue using `all-MiniLM-L6-v2` cosine similarity + context-preserving alias expansion (`SKILL_HAVE_THRESHOLD=0.75`, `SKILL_PARTIAL_THRESHOLD=0.50`). Caps generic substring containment and pure embedding similarity on vendor software below `Have` so generic inputs (e.g., `Excel`, `SQL`, `Power BI`) do not falsely prove proficiency in specialized products (`DealMaven Modeling ToolPack for Excel`, `Microsoft SQL Server`, `Oracle Business Intelligence Enterprise Edition`).
  - Uses all O\*NET task statements for `onet_code` when corroborating software relevance.
  - Statuses: `Have`, `Partial`, `Missing`, `Not provided` (when no user skills are supplied), and `Unavailable`.
- **Learning Resources ([`src/ai_job_analyzer/resources.py`](src/ai_job_analyzer/resources.py)):**
  - Excludes `Have` skills; ranks `Missing` supported `Core`/`Important` technical and knowledge gaps ahead of `Inferred Competency`, `Partial`, and `Unclassified` software (capping `Unclassified` supplementary items).
  - Generates targeted search links on Coursera, edX, Udemy, and YouTube (honestly marked `(Search link)`, `verified="false"`), plus optional Tavily API results when `TAVILY_API_KEY` is configured. Labels recommendations as **Suggested Learning Areas** when no current skills are supplied.
- **Related Career Paths ([`src/ai_job_analyzer/careers.py`](src/ai_job_analyzer/careers.py)):**
  - Ranks adjacent O\*NET occupations by cached profile embedding similarity (excluding the source code) and labels them as **similarity-based suggestions**, not guaranteed career transitions.

---

## 10. Evidence, Score Integrity & Known Limitations

The HTML report ([`src/ai_job_analyzer/report.py`](src/ai_job_analyzer/report.py)) includes an **Evidence & Score Integrity** panel distinguishing:
- **Classification Coverage:** `%` of analyzed tasks that received a valid exposure score (not source completeness).
- **O\*NET Rating Coverage:** `%` of official O\*NET tasks with empirical `task_ratings.csv` `Importance` weights (supplementary tasks excluded from denominator).
- **Source Completeness:** Completeness of O\*NET task statements beyond the records in `data/` cannot be independently established; small official task counts are not treated as missing data.
- **Task Provenance:** Separate counts/percentages for `O*NET Official Task`, `AI-Generated Supplementary Task`, and `Offline Template Task`.

**Known Limitations:**
- Offline heuristic mode maps tasks into 3 discrete tiers (`25.0`, `50.0`, `70.0`); finer task differentiation requires `GROQ_API_KEY`.
- `122` occupations lack `Skills.txt` (30.1) and `106` lack `Knowledge.txt` (31.0), falling back to unrated `Inferred Competency`.
- Not every O\*NET occupation has been individually validated, and `scripts/benchmark.py` remains `pending_dataset` (no Felten et al. AIOE CSV in `data/`).
- No ML model was trained from scratch; the system uses pre-trained `all-MiniLM-L6-v2` embeddings and optional Groq LLM inference.
- Public deployment is not configured in this repository.

---

## 11. Technology Stack & Project Architecture

- **Stack:** Python `>=3.11`, Gradio (`>=4.44.0`), pandas (`>=2.2.0`), NumPy (`>=1.26.0`), SciPy (`>=1.11.0`), Pydantic (`>=2.6.0`), `sentence-transformers` (`>=2.6.0`, `all-MiniLM-L6-v2`), `faiss-cpu` (`>=1.8.0`), `groq` (`>=0.11.0`), `python-dotenv`, `requests`, `pytest`.

```text
.
├── app.py                              # Gradio UI entrypoint & state callbacks
├── pyproject.toml                      # Package metadata, build configuration, and pytest settings
├── requirements.txt                    # Runtime dependencies
├── requirements-dev.txt                # Development/test dependencies
├── .env.example                        # Environment variable template
├── .gitignore                          # Excludes .env, .venv, caches, *.egg-info/
├── data/                               # O*NET 31.0 CSVs + Knowledge.txt (31.0) + Skills.txt (30.1)
├── notebook/
│   └── AI_Job_Evolution_Analyzer .ipynb # Original reference notebook (preserved)
├── screenshots/                        # Reference UI screenshots
├── scripts/
│   ├── benchmark.py                    # Felten AIOE Spearman benchmark script
│   └── eval_rag.py                     # RAG evaluation script
├── src/ai_job_analyzer/                # Core reusable Python package
│   ├── __init__.py
│   ├── config.py                       # Settings & .env loader
│   ├── data_loader.py                  # O*NET CSV/TSV loading & task-rating aggregation
│   ├── matcher.py                      # Ranked top-3 O*NET matcher & grounded explanations
│   ├── task_analysis.py                # 7-dimension contextual classifier & LLM task scoring
│   ├── scoring.py                      # Deterministic exposure formula & official/blended breakdown
│   ├── rag.py                          # Persistent FAISS RAG store with onet_code filtering
│   ├── skills.py                       # Full-catalogue skill-gap analysis & corroboration
│   ├── careers.py                      # Adjacent O*NET career similarity recommendations
│   ├── resources.py                    # Prioritized learning search links & optional Tavily
│   ├── llm_client.py                   # Groq client with retries, validation & SQLite cache
│   ├── validation.py                   # Pydantic schemas & JSON extraction
│   ├── report.py                       # Consolidated HTML report & integrity disclosures
│   └── pipeline.py                     # JobEvolutionPipeline orchestration & AnalysisResult
└── tests/                              # Pytest unit, regression & integration suite
```

### Website Team Integration Contract (`JobEvolutionPipeline`)

```python
from ai_job_analyzer.config import get_settings
from ai_job_analyzer.pipeline import JobEvolutionPipeline

# Initialize once per backend worker process (loads O*NET data, embedder, and FAISS index)
pipeline = JobEvolutionPipeline(settings=get_settings(), init_rag=True)

resolution = pipeline.suggest_occupations("Data Analyst")
result = pipeline.analyze(
    job_role="Data Analyst",
    job_description="",
    current_skills="Excel, SQL, Python, Power BI",
    confirmed_onet_code="15-2051.01",
    confirmed_onet_title="Business Intelligence Analysts",
    force_custom=False,
)
```

`AnalysisResult` fields: `report_html` (`str`), `analysis_df` (`DataFrame`), `skills_df` (`DataFrame`), `careers_df` (`DataFrame`), `resources` (`list[dict]`), `overall_score` (`float | None`), `resolution` (`dict`), `metadata` (`dict` including `classification_coverage`, `onet_rating_coverage`, `task_provenance_summary`, `rag_usage`, `official_only_score`, `blended_score`, `score_composition`, and `timings_s`). Each backend worker process loads its own O\*NET data, embedding model, and FAISS index, so size worker counts to available RAM.

---

## 12. Installation, Environment Variables, Running & Testing

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

pip install -e .
# For development/testing:
pip install -r requirements-dev.txt
```

Copy `.env.example` to `.env` (all values optional; `GROQ_API_KEY` and `TAVILY_API_KEY` may be left blank for offline mode):

```bash
GROQ_API_KEY=
GROQ_MODEL=llama-3.3-70b-versatile
EMBEDDING_MODEL=all-MiniLM-L6-v2
SKILL_HAVE_THRESHOLD=0.75
SKILL_PARTIAL_THRESHOLD=0.50
TAVILY_API_KEY=
GRADIO_SHARE=false
GRADIO_SERVER_NAME=0.0.0.0
GRADIO_SERVER_PORT=7860
```

Run the Gradio application:

```bash
python app.py
```

Run the test suite:

```bash
pytest -q tests/
```

**Example roles to test:** `Data Analyst` (confirming `15-2051.01` Business Intelligence Analysts vs `15-2051.00` Data Scientists), `Plumber` (`47-2152.00`), `Financial Analyst` (`13-2051.00`), `Engineering Teachers, Postsecondary` (`25-1032.00`), `Cybersecurity Analyst` (`15-1212.00`), `Registered Nurse` (`29-1141.00`), and `AI Automation Engineer` (custom occupation).

---

## 13. Future Improvements

- Add external empirical benchmark datasets (e.g., Felten et al. AIOE) to enable `scripts/benchmark.py` correlation checks.
- Expand optional REST API wrapper examples for multi-worker web deployments.
- Support additional calibrated occupational skill/task datasets as O\*NET releases evolve.

---

## 14. O*NET Attribution & Licensing

This project includes information from the **O\*NET 31.0 Database** and the **O\*NET 30.1 Database** (`Skills.txt`), developed by the **National Center for O\*NET Development** for the **U.S. Department of Labor, Employment and Training Administration (USDOL/ETA)**.

- **Official Source:** [https://www.onetcenter.org/database.html](https://www.onetcenter.org/database.html)
- **License Documentation:** [https://www.onetcenter.org/license_db.html](https://www.onetcenter.org/license_db.html)
- **License:** [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)
- **Notice of Modification & Non-Endorsement:** AI Job Evolution Analyzer filters, joins, normalizes, embeds, and scores the original O\*NET data. USDOL/ETA and the National Center for O\*NET Development have not approved, endorsed, or tested these modifications or derived scores. O\*NET® is a trademark of USDOL/ETA.

---

## 15. Author & Repository

- **Repository:** [https://github.com/bhoomika0529/AI-Job-Evolution-Analyzer](https://github.com/bhoomika0529/AI-Job-Evolution-Analyzer) (`main`)
- **Author:** Bhoomika Meti (`bhoomika0529`)
