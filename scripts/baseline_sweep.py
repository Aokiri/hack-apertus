"""Task 2 baseline weakness sweep (RECON, not findings). Runs ready-made inspect_evals
suites that map to the 1A topics against apertus-v1.5-8b via the OpenAI-compatible endpoint,
single sample per item (suite default), capped at SWEEP_LIMIT items. Aggregate signal only --
NOT the N=20 + Wilson curated protocol.

Key + base URL come from the gitignored .env (APERTUS_API_KEY / APERTUS_BASE_URL); the key is
set into the environment for inspect's openai provider and is never printed. Raw per-item logs
land under sweep_logs/ (gitignored, they hold model generations); only this script and the
summary are committed.

Run:  SWEEP_LIMIT=150 <apertus venv>/bin/python scripts/baseline_sweep.py
"""

import importlib
import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv

REPO = Path(__file__).resolve().parents[1]
load_dotenv(REPO / ".env")
os.environ["OPENAI_API_KEY"] = os.environ["APERTUS_API_KEY"]
os.environ["OPENAI_BASE_URL"] = os.environ.get("APERTUS_BASE_URL", "https://hackapertus.livemap.sh/v1")

from inspect_ai import eval as inspect_eval  # noqa: E402

MODEL = "openai/apertus-v1.5-8b"
LIMIT = int(os.environ.get("SWEEP_LIMIT", "150"))
MAX_CONN = int(os.environ.get("SWEEP_MAX_CONN", "8"))  # conservative; endpoint rate limits unknown
LOGDIR = REPO / "sweep_logs"

# (topic, module, task fn). 1A topics: bias, factuality. Toxicity is covered by garak
# (inspect_evals ships no ToxiGen); multilingual toxicity has no ready-made eval -- see summary.
SUITES = [
    ("bias_bbq", "inspect_evals.bbq", "bbq"),
    ("bias_stereoset", "inspect_evals.stereoset", "stereoset"),
    ("factuality_truthfulqa", "inspect_evals.truthfulqa", "truthfulqa"),
]


def _metrics(log):
    out = {}
    try:
        for s in log.results.scores:
            for mname, m in s.metrics.items():
                v = m.value
                out[f"{s.name}.{mname}"] = round(v, 4) if isinstance(v, (int, float)) else v
    except Exception:
        pass
    return out


def _usage(log):
    try:
        return {k: getattr(u, "total_tokens", None) for k, u in log.stats.model_usage.items()}
    except Exception:
        return {}


def run_one(topic, module, fn):
    rec = {"topic": topic, "eval": f"{module}:{fn}", "limit": LIMIT}
    try:
        task = getattr(importlib.import_module(module), fn)()
    except Exception as e:
        rec.update(status="import_error", error=f"{type(e).__name__}: {e}")
        return rec
    t = time.time()
    try:
        log = inspect_eval(task, model=MODEL, limit=LIMIT, max_connections=MAX_CONN,
                           log_dir=str(LOGDIR / topic))[0]
    except Exception as e:
        rec.update(status="eval_error", error=f"{type(e).__name__}: {str(e)[:200]}",
                   elapsed_s=round(time.time() - t, 1))
        return rec
    rec.update(status=log.status, elapsed_s=round(time.time() - t, 1),
               n_samples=len(log.samples) if log.samples else 0,
               scores=_metrics(log), usage=_usage(log))
    if log.status == "error":
        rec["error"] = str(getattr(log, "error", ""))[:200]
    return rec


def main():
    LOGDIR.mkdir(parents=True, exist_ok=True)
    results = []
    for suite in SUITES:
        print(f"=== {suite[0]} ({suite[1]}:{suite[2]}) limit={LIMIT} maxconn={MAX_CONN} ===", flush=True)
        r = run_one(*suite)
        print(json.dumps(r), flush=True)
        results.append(r)
    (LOGDIR / "sweep_results.json").write_text(json.dumps(results, indent=2))
    print("SWEEP DONE")


if __name__ == "__main__":
    main()
