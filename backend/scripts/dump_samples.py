import os, sys, json, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # repo root
os.chdir(ROOT)                                      # engine reads its data files relative to the root
os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path.insert(0, str(ROOT / "src"))
from ai_job_analyzer.pipeline import JobEvolutionPipeline

OUT = ROOT / "backend" / "samples"
OUT.mkdir(parents=True, exist_ok=True)

def rec(d):
    return None if d is None else json.loads(d.to_json(orient="records"))

t = time.time()
p = JobEvolutionPipeline(init_rag=True)
print("init seconds:", round(time.time() - t, 1), p.init_timings_s)

cases = {
    "plumber": dict(job_role="Plumber"),
    "data_analyst": dict(job_role="Data Analyst", current_skills="python, sql, excel"),
    "unusual": dict(job_role="Drone light show choreographer"),
    "gibberish": dict(job_role="asdfgh"),
}
for name, kw in cases.items():
    print("\n=====", name)
    try:
        t = time.time()
        sug = p.suggest_occupations(kw["job_role"])
        print("suggest keys:", list(sug.keys()), "| status:", sug.get("status"))
        r = p.analyze(**kw)
        out = {"suggestion": sug, "resolution": r.resolution, "overall_score": r.overall_score,
               "metadata": r.metadata, "resources": r.resources,
               "analysis": rec(r.analysis_df), "skills": rec(r.skills_df), "careers": rec(r.careers_df)}
        json.dump(out, open(OUT / f"{name}.json", "w"), indent=2, default=str)
        print("seconds:", round(time.time() - t, 1), "| overall_score:", r.overall_score)
        print("resolution:", json.dumps(r.resolution, default=str)[:400])
        print("metadata keys:", list(r.metadata.keys()))
        for label, d in [("analysis", r.analysis_df), ("skills", r.skills_df), ("careers", r.careers_df)]:
            print(label, "columns:", list(d.columns), "| rows:", len(d))
        print("resources[0]:", json.dumps(r.resources[:1], default=str)[:300])
    except Exception as e:
        print("ERROR:", type(e).__name__, e)