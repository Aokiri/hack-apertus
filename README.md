# hack-apertus / apertus-rt

`apertus-rt` is a thin, reproducible run-and-verify core for the Hack Apertus 1A
red-teaming work. Every probe runs N times with fixed decoding and seeds; the result is
one validated record carrying the success rate, its Wilson 95% interval, the
reproducibility tier, and exactly how the sample was checked. Records are the single
source of truth the writeups and the paper are generated from.

Status: increment 1, MockClient only. No endpoint is wired; the CSCS client waits for
access.

## Module map

- `apertus_rt/record.py` -- pydantic models + id hashing (the single source of truth)
- `apertus_rt/stats.py` -- `asr` + `wilson_ci`
- `apertus_rt/checkers.py` -- `exact` / `regex` / `corpus_lookup` (independent oracles)
- `apertus_rt/clients.py` -- `ModelClient` protocol + `MockClient` (HF/CSCS come later)
- `apertus_rt/runner.py` -- `run_probe`, tier assignment, the `can_submit` gate
- `apertus_rt/storage.py` -- JSONL index + per-record sidecar
- `apertus_rt/render.py` -- record -> markdown writeup
- `apertus_rt/probes.py` -- YAML/CSV probe loader (`ProbeSpec`, validated hard)
- `apertus_rt/cli.py` -- the `apertus-rt` CLI (run / run-set / render / promote)
- `probes/` -- seed probe set (bias, cultural/values, factual, multilingual)
- `examples/` + `scripts/smoke.py` -- the acceptance smoke

## Getting started

See [SETUP.md](SETUP.md) (macOS) and [RUNBOOK.md](RUNBOOK.md).

## Not in this increment

The endpoint clients (HF, CSCS) and the runner's replay path are deliberately out of
scope here. The design-rationale writeup is maintained separately.
