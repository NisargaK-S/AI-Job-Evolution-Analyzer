# Calibration of band cut-offs and the low-match cutoff

All values live in `app/band_thresholds.json` and are read by `app/bands.py`. Recompute with
`python backend/scripts/calibrate_thresholds.py --labels <occ_level.csv> --label-col human_rating_beta`.

## Score bands (relative, not a risk verdict)
A band says which third of O*NET occupations a score falls in. Engine and model scores have different
distributions, so each source has its own cut-offs.

| Source | low below | high from | Derived from |
|---|---|---|---|
| engine | 30.0 | 37.5 | terciles of `overall_score` over all 1,016 O*NET occupations (1,011 scored), offline mode |
| model | 16.0 | 41.2 | terciles of Eloundou et al. `human_rating_beta` x 100 (923 occupations) |

Why the old 35 / 65 placeholders were replaced: the offline engine scores only span 25-70 (mean 35.2). With 35 / 65,
58% of occupations were "low" and 0.6% "high", so the label carried almost no information.

Caveats (also recorded in the JSON):
- Engine bands are provisional. Offline scores tie heavily (219 occupations score exactly 25, 91 exactly 30). Recompute
  with a Groq key before the final demo, because LLM ratings will spread the distribution.
- Model bands: the target is confirmed. The model's `metrics.json` says `human_rating_beta`, `0-100 percentage (fraction * 100)`,
  n = 923, the same column and scale used for the 16.0 / 41.2 cut-offs. Recompute only if the model is retrained on a different target.
- Engine bands now only apply when the model cannot score a matched occupation (input unlike the training data, or the model
  failed to load); custom roles get no band. They are low priority and were not recomputed with LLM scores
  (about 45 s per occupation, roughly 12 hours for all of O*NET).
- The engine's offline scores correlate only moderately with the Eloundou labels (Spearman 0.39 for human, 0.46 for GPT-4
  labels, n = 923). Worth a sentence in the report.

## The trained model (what the model band means)
Ridge regression on MiniLM embeddings of the occupation's O*NET text, trained on the Eloundou et al. (2023) human ratings
(`human_rating_beta` x 100). From its `metrics.json`:

| Evaluation | R² | Spearman | MAE (points) |
|---|---|---|---|
| Held-out test, grouped by SOC code (182 occupations) | 0.78 | 0.89 | 7.7 |
| 5-fold grouped cross-validation | 0.74 | 0.875 | 8.1 |
| Baseline: always predict the mean | 0.00 | 0.00 | 18.2 |

Splits are grouped by SOC group, so related occupations never sit on both sides. Error grows a little for occupations
unlike the training data (MAE 9.8 in the least similar decile range, 7.5 in the most similar). The API returns the held-out
MAE as `modelTypicalError`. The score is an estimate of agreement with the 2023 human ratings of exposure to language models,
not a forecast.

## Low-confidence match cutoff: 0.65 (was 0.60)
Measured on 1,000 perturbed real alternate titles (a word dropped, a typo, or lower-cased), offline, no embedder:

| cutoff | inputs flagged | flagged that are wrong | unflagged that are wrong | wrong matches caught |
|---|---|---|---|---|
| 0.60 | 1.2% | 92% | 20.5% | 11 / 214 |
| **0.65** | **5.9%** | **71%** | **18.3%** | **42 / 214** |
| 0.70 | 20.0% | 36% | 17.8% | 72 / 214 |

0.65 is the knee: flagged matches are about four times as likely to be wrong as unflagged ones, at a cost of flagging 6%
of valid inputs. It is also above every wrong non-generic match among the out-of-vocabulary probes (max 0.633:
"Prompt engineer" -> Petroleum Engineers), which 0.60 let through.
Limitation: most wrong matches (172 / 214) score above any cutoff, so this warning is a backstop. The
"confirm the occupation" step is the main protection. Rerun with the embedder on a normal machine.
