import json, collections
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "samples"
vals = collections.defaultdict(collections.Counter)
for f in sorted(S.glob("*.json")):
    d = json.load(open(f))
    for k in ["Classification", "Score_Status", "Signal_Status", "Ratings_Source", "Task_Provenance", "Included_In_Aggregate"]:
        for r in d["analysis"]:
            vals["analysis." + k][str(r.get(k))] += 1
    for k in ["Status", "Category", "Priority", "Source"]:
        for r in d["skills"]:
            vals["skills." + k][str(r.get(k))] += 1
    for r in d["resources"]:
        vals["resources.mode"][str(r.get("mode"))] += 1
        vals["resources.status"][str(r.get("status"))] += 1
    for k in ["match_status", "task_source", "ratings_source", "signal_mode"]:
        vals["metadata." + k][str(d["metadata"].get(k))] += 1
    vals["resolution.status"][d["resolution"]["status"]] += 1
for k, c in vals.items():
    print(k, dict(c))

d = json.load(open(S / "plumber.json"))
print("\nMETADATA (plumber):")
print(json.dumps(d["metadata"], indent=1, default=str)[:3500])
for name in ["analysis", "skills", "resources", "careers"]:
    print(f"\n{name.upper()}[0]:")
    print(json.dumps(d[name][0], indent=1, default=str))