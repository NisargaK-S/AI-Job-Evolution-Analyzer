"""Recomputes the numbers in app/band_thresholds.json from data. Run from anywhere:

    python backend/scripts/calibrate_thresholds.py [--labels occ_level.csv] [--label-col human_rating_beta]

  1. engine bands: runs the engine over every O*NET occupation (offline heuristic unless GROQ_API_KEY is set)
     and prints the 33.3rd / 66.7th percentiles of overall_score.
  2. model bands (optional): same percentiles of an Eloundou et al. label column x100.
  3. match cutoff: top-1 accuracy of perturbed real aliases vs score, plus out-of-vocabulary probes.
It only PRINTS suggestions. Copy the values into band_thresholds.json deliberately.
The engine is loaded WITH its embedder if available (as in production), so run it on your own machine for final numbers."""
import argparse
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import pandas as pd  # noqa: E402
from ai_job_analyzer.pipeline import JobEvolutionPipeline  # noqa: E402

OOV = ["Drone light show choreographer", "Vibe coder", "Prompt engineer", "TikTok influencer", "Metaverse architect",
       "Crypto whisperer", "Chief happiness wizard", "asdfgh", "qwerty zzz", "xyz"]


def perturb(t: str, rng: random.Random) -> str:
    w, r = t.split(), rng.random()
    if r < .4 and len(w) > 1:
        w.pop(rng.randrange(len(w)))
        return " ".join(w)
    if r < .7 and len(t) > 5:
        i = rng.randrange(1, len(t) - 1)
        return t[:i] + t[i + 1:]
    return t.lower()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels"), ap.add_argument("--label-col", default="human_rating_beta")
    ap.add_argument("--alias-probes", type=int, default=1000)
    ap.add_argument("--no-embedder", action="store_true")
    a = ap.parse_args()
    p = JobEvolutionPipeline(init_rag=False, load_embedder=not a.no_embedder)

    occ = p.datasets.occupation_data
    t0, scores = time.time(), []
    for code, title in zip(occ["O*NET-SOC Code"], occ["Title"]):
        r = p.analyze(job_role=title, confirmed_onet_code=code, confirmed_onet_title=title)
        scores.append(r.overall_score)
    s = pd.Series(scores).dropna()
    q = s.quantile([1 / 3, 2 / 3]).round(1).tolist()
    print(f"\n[engine] n={len(s)} ({time.time() - t0:.0f}s) low_below={q[0]} high_from={q[1]} min={s.min()} max={s.max()}")
    print(f"         share of the 35/65 placeholders: low {(s < 35).mean():.0%}, high {(s >= 65).mean():.1%}")

    if a.labels:
        v = pd.read_csv(a.labels)[a.label_col] * 100
        q = v.quantile([1 / 3, 2 / 3]).round(1).tolist()
        print(f"[model]  n={len(v)} column={a.label_col} low_below={q[0]} high_from={q[1]}  (use the SAME target/scaling as training)")

    rng = random.Random(7)
    titles = p.datasets.job_titles
    jt = titles.drop_duplicates("Job Title").sample(a.alias_probes, random_state=11)
    rows = []
    for t in jt["Job Title"]:
        owners = set(titles.loc[titles["Job Title"] == t, "O*NET-SOC Code"])      # an alias can belong to several occupations
        res = p.suggest_occupations(perturb(str(t), rng))
        rows.append((res.get("onet_code") in owners, res.get("match_score") or 0))
    df = pd.DataFrame(rows, columns=["ok", "score"])
    print(f"\n[match] perturbed real aliases: n={len(df)} top-1 accuracy={df.ok.mean():.3f}")
    for c in (.55, .6, .65, .7, .75):
        f, k = df[df.score < c], df[df.score >= c]
        print(f"        cutoff {c}: flagged {len(f) / len(df):.1%} | wrong among flagged {1 - f.ok.mean() if len(f) else float('nan'):.1%}"
              f" | wrong among kept {1 - k.ok.mean():.1%} | wrong matches caught {(~df.ok & (df.score < c)).sum()}/{(~df.ok).sum()}")
    print("        out-of-vocabulary probes (a good cutoff is ABOVE every non-generic wrong match):")
    for q_ in OOV:
        r = p.suggest_occupations(q_)
        print(f"          {q_!r:36} -> {r.get('status'):9} {r.get('onet_title')} {r.get('match_score')}")


if __name__ == "__main__":
    main()
