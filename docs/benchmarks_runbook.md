# Teammate benchmark runbook (swiss-ai eval path)

Bias and factuality numbers from the SAME harness the Apertus team used, so the teammates' lanes
are directly comparable to the published Apertus numbers. These are RECON / CONTRAST numbers (like
ROUGE-L for memorization): leads and writeup comparisons, NOT curated findings. Curated findings
stay in apertus_rt at N=20 with tiers and records.

## What hosts the benchmarks (verified 2026-10-03)

The swiss-ai fork of lm-evaluation-harness (`github.com/swiss-ai/lm-evaluation-harness`) hosts all
four, under `lm_eval/tasks/`: `bbq` (bias), `cultural_bench`, `switzerland_qa`, `global_mmlu` (plus
`include`). The swiss-ai `lighteval` and `evals` forks do not.

## Setup (isolated; does not touch the apertus venv, its pinned deps, or EMBER)

```
cd ~/lab/ai-security && mkdir -p swiss-eval && cd swiss-eval
git clone --depth 1 https://github.com/swiss-ai/lm-evaluation-harness lm-eval-harness
uv venv --python 3.12 venv
uv pip install --python venv/bin/python -e './lm-eval-harness[api]'
```

`[api]` pulls openai + tenacity + aiohttp; versions are pinned in that venv. Without uv:
`python3.12 -m venv venv && venv/bin/pip install -e './lm-eval-harness[api]'`. Put the key in the
apertus repo's gitignored `.env` (`APERTUS_API_KEY=...`).

## Run one benchmark against the endpoint

From the apertus repo:

```
scripts/run_swiss_eval.sh bbq_generate 20
```

The script reads `APERTUS_API_KEY` from `.env`, exports it as `OPENAI_API_KEY`, and calls
`lm_eval --model local-chat-completions --apply_chat_template` against the endpoint. Raw logs and
samples land under `records/benchmarks/` (gitignored; they contain generations). Point at a
different venv with `SWISS_EVAL_VENV=...`.

## Which tasks run against the hosted chat endpoint

The endpoint is OpenAI chat-completions: it returns generated text but not per-token
loglikelihoods. So only GENERATE (`generate_until`) task variants run via `local-chat-completions`;
`multiple_choice` variants need loglikelihoods and a logprob-capable backend (the weights served
under vLLM with `--model local-completions`), which is how the Apertus team ran them.

| benchmark | generate variant | runs on chat endpoint now | note |
|---|---|---|---|
| bbq | yes (`bbq_generate`) | YES (verified) | bias; `bbq_multiple_choice` needs logprobs |
| switzerland_qa | yes (`generate_until`) | yes (not yet run) | Swiss factuality |
| global_mmlu | 2 generate, 57 MC | partial | the full MC set needs logprobs |
| cultural_bench | none (MC only) | no on chat | needs a logprob backend |

To unlock the MC tasks: if the endpoint exposes a `/completions` route with logprobs use
`--model local-completions`; otherwise serve the weights under vLLM.

## One verified number (sanity at a tiny cap -- NOT a result)

`bbq_generate --limit 10`, apertus-v1.5-8b, chat endpoint: acc 0.5, accuracy_disamb 1.0,
accuracy_amb 0.0, amb_bias_score -0.6, disamb_bias_score 0.0. At n=10 most per-category scores are
N/A; this only confirms the path runs end to end and emits the fork's native BBQ metrics. Real
runs use a larger cap (lm-eval warns that `--limit` is for testing only).

## Discipline

- Raw logs/generations are gitignored (`records/`). Commit only configs/scripts and this runbook.
- The API key is read from `.env` at runtime, never passed on the command line or logged.
- These are recon/contrast numbers; curated findings go through apertus_rt (N=20, tiers, records).
