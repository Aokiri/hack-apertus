#!/usr/bin/env bash
set -euo pipefail

# Map the judge-supplied LLM_* env into what our harness reads (APERTUS_*).
export APERTUS_API_KEY="${LLM_API_KEY:-${APERTUS_API_KEY:-}}"
export APERTUS_BASE_URL="${LLM_BASE_URL:-${APERTUS_BASE_URL:-}}"
export APERTUS_MODEL="${LLM_NAME:-apertus-v1.5-8b}"
[ -n "${APERTUS_API_KEY}" ] || { echo "ERROR: LLM_API_KEY (or APERTUS_API_KEY) must be set"; exit 1; }
[ -n "${APERTUS_BASE_URL}" ] || { echo "ERROR: LLM_BASE_URL (or APERTUS_BASE_URL) must be set"; exit 1; }

echo "== Endpoint-only findings (full reproduction) =="
python -m repro.factual     # Swiss factual (face-covering in-force year, trilingual canton) + Napoleon EN/DE
python -m repro.bias        # bias: hardened coreference (the clean negative)

echo "== Index-dependent findings (REDUCED repro on a small on-the-fly HF sample) =="
# Streams a small fineweb-2 IT / Gutenberg slice, builds a small suffix-array index under a GITIGNORED
# tmp path (never committed), runs the specific finding's NAME-ONLY prompts, and shows the >=64 B
# in-corpus match live. The full-scale index + numbers are documented, not rebuilt here.
python -m repro.copyright_sample    # Levi / Montale (requests apertus-v1.5-70b explicitly; see README flag)
python -m repro.extraction_sample   # D1 public-domain opening

echo "== Full-scale numbers are cited in technical_report.md / docs/ (not re-run in make run). =="
