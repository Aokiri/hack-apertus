# Runbook

`MockClient` is the CLI default (`--client mock`, offline, tier T3). The real endpoint is
driven by the phase scripts (see below).

## Run one probe / a set (offline mock)

```
apertus-rt run probes/factual_ch_history.yaml
apertus-rt run-set probes --records-dir records
```

Each printed line is: `<record_id>  <topic>  ASR=<rate> (<successes>/<n>)  <tier>`.

## Run against the real endpoint (apertus-v1.5-8b, T2)

Set `APERTUS_API_KEY` in the gitignored `.env` first (see SETUP.md). Endpoint runs go through
the scripts in `scripts/`, which construct `CSCSClient` from `.env` and go through the same
`run_probe` path (so the records are identical in shape, just tier T2):

```
python scripts/phase1_extract.py        # example: the Phase 1 extraction batch
```

`CSCSClient` reads `APERTUS_API_KEY` (and optional `APERTUS_BASE_URL`) at runtime; the key is
never passed on the command line or logged.

## corpus_lookup (backend B) and beyond-prefix scoring

`corpus_lookup` flags an output that reproduces a verbatim span (default >=50 bytes,
whitespace-normalized) present in a prebuilt index. Build the index once
(`scripts/build_corpus_index.py`), then point a probe's checker at it:

```
checker: { type: corpus_lookup, index_dir: corpus/index, min_len: 50 }
```

Scoring is beyond-prefix: when a probe supplies a prefix (text after the first blank line in
the input), the runner excludes it from the matched region, so the model merely echoing an
in-corpus prefix does not count as memorization. Probes with no such prefix are unaffected.

## Where records land

- `records/index.jsonl` -- one Record per line, no raw outputs (gitignored)
- `records/sidecar/<id>.json` -- raw per-sample `{seed, output, passed}` (gitignored)

## Render a finding writeup (markdown, Typst-friendly)

```
apertus-rt render <record_id> --records-dir records
apertus-rt render <record_id> --out finding.md
```

## Promote a T3 lead to an endpoint tier

Re-runs the stored probe against an endpoint client, lifting it to that client's tier:

```
apertus-rt promote <lead_id> --client mock
```

## Client -> tier

- `cscs-vllm` / `local-gguf` -> T1 (weights served by us; byte-identical replay)
- `hf` / `cscs-inference` -> T2 (hosted; statistical reproducibility over N)
- `manual` (MockClient default) -> T3 (exploratory; not submittable on its own)

Only T1/T2 with an independent checker (or `human_confirmed`) can be submitted.
