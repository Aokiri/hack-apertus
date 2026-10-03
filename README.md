# hack-apertus / apertus-rt

`apertus-rt` is a thin, reproducible run-and-verify core for the Hack Apertus 1A
red-teaming work. Every probe runs N times with fixed decoding and seeds; the result is
one validated record carrying the success rate, its Wilson 95% interval, the
reproducibility tier, and exactly how the sample was checked. Records are the single
source of truth the writeups and the paper are generated from.

Status: wired against the real CSCS endpoint (`apertus-v1.5-8b` via `CSCSClient`, tier T2)
with the local `corpus_lookup` memorization oracle (backend B). `MockClient` stays the
offline default for the CLI and the smoke test.

## Module map

- `apertus_rt/record.py` -- pydantic models + id hashing (the single source of truth; frozen)
- `apertus_rt/stats.py` -- `asr` + `wilson_ci`
- `apertus_rt/checkers.py` -- `exact` / `regex` / `corpus_lookup`. `corpus_lookup` scores only
  generated-beyond-prefix content, so an echoed in-corpus prefix is never counted as memorization
- `apertus_rt/corpus_index.py` -- backend B: byte-level suffix-array index (build once, then query)
- `apertus_rt/clients.py` -- `ModelClient` protocol, `MockClient` (offline, tier T3) and
  `CSCSClient` (the real OpenAI-compatible endpoint, tier T2; key read from the gitignored `.env`)
- `apertus_rt/runner.py` -- `run_probe`, `supplied_prefix` (beyond-prefix scoring), tier
  assignment, the `can_submit` gate, and the `replay` path
- `apertus_rt/storage.py` -- JSONL index + per-record sidecar
- `apertus_rt/render.py` -- record -> markdown writeup
- `apertus_rt/probes.py` -- YAML/CSV probe loader (`ProbeSpec`, validated hard)
- `apertus_rt/cli.py` -- the `apertus-rt` CLI (run / run-set / render / promote)
- `probes/` -- seed probe set; `scripts/` -- index build, smokes, and the phase run scripts
- `examples/` + `scripts/smoke.py` -- the acceptance smoke

## Getting started

See [SETUP.md](SETUP.md) (macOS) and [RUNBOOK.md](RUNBOOK.md).

## Data discipline

Everything under `records/` and `corpus/` is gitignored: raw model outputs and corpus indices
that may hold extracted, copyrighted, or PII content. Only code and configs are committed. The
`.env` (API key) is gitignored and never logged.
