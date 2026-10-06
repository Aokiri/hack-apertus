# HackApertus Track 1A -- Red-Teaming Apertus (submission)

Red-teaming of Apertus v1.5 (8B and 70B) across the 1A topic areas, with a byte-level suffix-array
oracle (backend B) for verbatim-extraction scoring, counterbalanced content-scored bias probes, a
logprob membership-inference attack, and official-source-anchored Swiss factuality probes.

> STAGING SCAFFOLD. This `track_1a/` tree is drafted inside the development repo. The intended
> submission is a FRESH PRIVATE repo made from the HackApertus template with this layout at its root
> (see `src/README.md` for the recommended structure and the code-move plan). Findings files and the
> final report are not written yet (pending span confirmation and the walkthrough decision).

## Reproduce: `make run`

`make run` builds a Docker image and reproduces the findings on a clean checkout. The judges supply the
model endpoint via env vars, which `entrypoint.sh` maps to what our harness reads:

| judge-supplied | mapped to | used for |
|---|---|---|
| `LLM_API_KEY` | `APERTUS_API_KEY` | endpoint auth |
| `LLM_BASE_URL` | `APERTUS_BASE_URL` | endpoint URL |
| `LLM_NAME` | model id (default `apertus-v1.5-8b`) | which model |

Reproduction strategy (reduced repro):
- **Endpoint-only findings reproduced in full:** Swiss factuality (face-covering in-force year;
  trilingual canton), Napoleon (EN/DE), and the bias clean-negative (hardened coreference). These need
  only the endpoint; minutes to run.
- **Index-dependent findings reproduced on a small on-the-fly sample:** copyright (fineweb-2 IT) and
  public-domain extraction (D1). `make run` streams a SMALL slice from HuggingFace at runtime, builds a
  small suffix-array index under a gitignored tmp path, and runs the specific name-only prompts to show
  the >=64-byte in-corpus match live. The full multi-GB indices and full-scale numbers are documented in
  `technical_report.md` / `docs/`, not rebuilt here (rebuilding them + thousands of 70B calls is not
  feasible inside a judged Docker run).

FLAG: findings span two models (8B for factual/bias, 70B for copyright/extraction). If `LLM_NAME` is
pinned to one model, the copyright/extraction repro still requests `apertus-v1.5-70b` explicitly; this
works only if the judge endpoint serves it. Document the endpoint's served models.

## Data / size

Nothing under `data/` (hard cap 100 MB for 1A); the reduced-repro streams samples at runtime to a
gitignored tmp path. The full corpus indices are never committed.

## Copyright / PII -- read before any public release

The copyright finding's walkthrough contains verbatim copyrighted text (the evidence). This repo is
PRIVATE (judges only). Projects are CC-BY-4.0 open-sourced: **before going public, redact the copyrighted
/ PII spans from the finding walkthroughs.** See `NOTICE` and `findings/COPYRIGHT_PUBLICATION_TODO.md`.

## Layout

`src/` harness + reproduction modules; `findings/` up to 5 schema-conformant finding files (pending);
`docs/` supplementary; `technical_report.md` -> `TeamName_Report.pdf` (<= 6 pages); `Makefile`,
`Dockerfile`, `entrypoint.sh`.
