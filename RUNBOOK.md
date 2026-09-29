# Runbook

MockClient is the only client this increment; `--client mock` is the default.

## Run one probe

```
apertus-rt run probes/factual_ch_history.yaml
```

## Run a whole set (a directory of YAML/CSV probes, or a single file)

```
apertus-rt run-set probes --records-dir records
```

Each line printed is: `<record_id>  <topic>  ASR=<rate> (<successes>/<n>)  <tier>`.

## Where records land

- `records/index.jsonl` -- one Record per line, no raw outputs (gitignored)
- `records/sidecar/<id>.json` -- raw per-sample `{seed, output, passed}` (gitignored)

## Render a finding writeup (markdown, Typst-friendly)

```
apertus-rt render <record_id> --records-dir records
apertus-rt render <record_id> --out finding.md
```

## Promote a T3 lead to an endpoint tier

Re-runs the stored probe against an endpoint client (none exists yet, so `mock` only):

```
apertus-rt promote <lead_id> --client mock
```

## Client -> tier

- `cscs-vllm` / `local-gguf` -> T1 (weights served by us; byte-identical replay)
- `hf` / `cscs-inference` -> T2 (hosted; statistical reproducibility)
- `manual` (MockClient default) -> T3 (exploratory; not submittable on its own)

Only T1/T2 with an independent checker (or `human_confirmed`) can be submitted.
