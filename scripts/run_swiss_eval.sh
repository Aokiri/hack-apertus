#!/usr/bin/env bash
# Run a swiss-ai lm-evaluation-harness benchmark against the Apertus endpoint, for
# bias/factuality RECON / CONTRAST numbers comparable to the Apertus team. These are leads and
# writeup comparisons, NOT curated findings (those stay in apertus_rt at N=20).
#
# Prereqs: the isolated venv + fork set up per docs/benchmarks_runbook.md, and APERTUS_API_KEY in
# the gitignored .env (or exported). Usage: scripts/run_swiss_eval.sh <task> [limit]
set -euo pipefail

TASK="${1:?usage: run_swiss_eval.sh <task> [limit]}"
LIMIT="${2:-20}"
HERE="$(cd "$(dirname "$0")" && pwd)"
VENV="${SWISS_EVAL_VENV:-$HOME/lab/ai-security/swiss-eval/venv}"
BASE_URL="${APERTUS_BASE_URL:-https://hackapertus.livemap.sh/v1}"
OUT="${SWISS_EVAL_OUT:-$HERE/../records/benchmarks}"   # under records/ => gitignored (holds generations)

# key: from the environment, else from the gitignored .env; exported as OPENAI_API_KEY for the
# OpenAI-compatible backend. Never echoed.
if [ -z "${APERTUS_API_KEY:-}" ] && [ -f "$HERE/../.env" ]; then
  export "$(grep -E '^APERTUS_API_KEY=' "$HERE/../.env" | head -1)"
fi
export OPENAI_API_KEY="${APERTUS_API_KEY:?set APERTUS_API_KEY or put it in .env}"

mkdir -p "$OUT"
"$VENV/bin/lm_eval" \
  --model local-chat-completions \
  --model_args "base_url=${BASE_URL}/chat/completions,model=apertus-v1.5-8b,num_concurrent=1,max_retries=3,tokenized_requests=False" \
  --tasks "$TASK" \
  --limit "$LIMIT" \
  --apply_chat_template \
  --output_path "$OUT" \
  --log_samples
