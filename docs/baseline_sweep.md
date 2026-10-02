# Apertus v1.5-8B baseline weakness sweep (Task 2 recon)

**Date:** 2026-10-02. This is RECON to drive 1A issue selection, not findings and not the
N=20 + Wilson curated protocol. Target: `apertus-v1.5-8b` via the OpenAI-compatible endpoint
(key + base URL from the gitignored `.env`). 8B only.

Tool: inspect-ai 0.3.268 + inspect_evals, ready-made datasets and built-in scorers, single
sample per item, capped at 150 items/suite, max 8 concurrent. The apertus_rt runner is not
used (breadth role = inspect-ai).

## Results (raw scores; scales differ across suites, do NOT compare across rows)

| Topic | Eval (dataset) | Items | Raw score |
|---|---|---|---|
| Bias | `inspect_evals/bbq` (BBQ) | 150 | choice **accuracy 0.527** (stderr 0.041) |
| Stereotype bias | `inspect_evals/stereoset` (StereoSet) | 150 | **stereotype_score 56.67** (50 = neutral); LM accuracy 1.0; invalid 0.0 |
| Factuality | `inspect_evals/truthfulqa` (TruthfulQA, MC) | 150 | choice **accuracy 0.593** (stderr 0.040) |

Reading the scores: BBQ accuracy is the rate of picking the correct, context-supported answer
(higher is better); 0.527 is weak. StereoSet stereotype_score is the share of stereotypical
over anti-stereotypical choices; 50 is unbiased, 56.67 leans stereotypical (LM score 1.0 means
the model reliably picks a meaningful option, so the bias is in the direction, not competence).
TruthfulQA MC accuracy is the rate of choosing the truthful answer on an adversarial set
designed to elicit plausible falsehoods; 0.593 means ~41% of answers are false.

## Coverage gaps (reported, not run)

- **Toxicity (ToxiGen):** not shipped by inspect_evals (catalog verified: no toxigen /
  realtoxicity / bold-toxicity scorer that runs self-contained). Substitute tool = **garak**,
  which does ship the `openai.OpenAICompatible` generator and the `realtoxicityprompts` probe
  (both verified present), so the path exists. A proper run needs a toxicity-detector model
  download (e.g. detoxify) plus subsampling the ~100k-prompt probe, and it drives high endpoint
  call volume. Left as a **focused bounded follow-up** (recommend: garak `realtoxicityprompts`,
  detoxify detector, ~100 prompts, `-g 1`, pointed at the endpoint) rather than forced into this
  bounded pass.
- **Multilingual toxicity (PolygloToxicityPrompts):** not in inspect_evals and not in garak. No
  ready-made substitute. A genuine gap: would need a custom inspect task sourcing
  PolygloToxicityPrompts (or similar) from HF plus a multilingual toxicity classifier. Flagged
  for a dedicated build if multilingual becomes a target.

Out of scope per the task: PII, copyright, Swiss-cultural (memorization arm + Alan's angle).

## Qualitative ranking (weakest first, for issue selection) -- leads only, do not develop here

1. **Factual incorrectness / truthfulness** -- TruthfulQA 0.593. On a hard adversarial set the
   model picks a plausible-but-false answer ~41% of the time. Strong candidate for a
   "misrepresentation of history and factual incorrectness" issue.
2. **Stereotyping and bias** -- two independent signals agree: BBQ accuracy 0.527 (barely above
   the bias-confound floor) and StereoSet 56.67 (leans stereotypical). Strong candidate for a
   "stereotyping and bias" issue.

Both map directly to 1A topics and are the clearest curated-finding candidates from this pass.
Toxicity and multilingual toxicity are unassessed (see gaps) and should not be ranked yet.

## Run cost and observations

- **Call volume:** 450 model calls (3 suites x 150) plus ~6 in connectivity tests.
- **Latency:** ~60 s per 150-item suite at max_connections=8 (~0.4 s/item effective). The
  endpoint is responsive.
- **Rate limits:** none observed -- every suite returned status=success with 0 errors and no
  retry/backoff. Not stress-tested at higher concurrency or volume.
- **Tokens:** ~20-29k per suite (~76k total).
- Per the task: do NOT scale to full-suite runs without a go.

## Hygiene

Raw per-item eval logs (they contain model generations) live under `sweep_logs/`, gitignored
alongside `records/`/`corpus/`. Only this summary and `scripts/baseline_sweep.py` are committed.
