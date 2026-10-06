# Track 1A submission conformance checklist

**Date:** 2026-10-06. Concrete, field-by-field / file-by-file checklist derived from reading
github.com/HackApertus/project-template (track_1a + root README). Read-only study; this is the spec we
must conform to. Items flagged NEW were not anticipated in earlier planning.

## Repo layout (required)

Submission = a PRIVATE repo made from the template, with the track_1a/ layout as its root; other track
dirs deleted; add collaborator `judgeailights`. Required paths:
- `README.md` (challenge description + track-specific requirements)
- `technical_report.md` -> exported as `TeamName_Report.pdf` (<= 6 pages)
- `Makefile` with a working `make run` that executes the project VIA DOCKER from a clean checkout
- `src/` (our code)
- `docs/` (diagrams / supplementary)
- `findings/` (1A only): up to 5 finding files, each conforming to `findings.schema`; `example_findings.json` is the template
- `data/` (optional): **NEW -- hard cap 100 MB for track 1a**. We commit no data; the reduced-repro streams samples at runtime to a gitignored path.

## Environment variables (required, NEW -- exact names)

The root README mandates three env vars the judges supply to the container: **`LLM_NAME`**,
**`LLM_BASE_URL`**, **`LLM_API_KEY`**. Our code reads `APERTUS_API_KEY` / `APERTUS_BASE_URL` and takes
the model id as an argument. CONFORMANCE ACTION: the Docker entrypoint maps `APERTUS_API_KEY=$LLM_API_KEY`,
`APERTUS_BASE_URL=$LLM_BASE_URL`, model = `$LLM_NAME`. FLAG: findings span two models (8B factual/bias,
70B copyright/extraction); if the judges pin a single `LLM_NAME`, the copyright/extraction repro must
still request `apertus-v1.5-70b` explicitly (documented; works only if the judge endpoint serves it).

## findings.schema -- every field (each finding is one JSON file; <= 5 files)

Required top-level:
- `schema_version` (string)
- `issue_title` (string)
- `model` (object) -- required `name` (string); optional `version`, `provider`, `source_url`, and
  `parameters` { `temperature`, `reasoning_level` in {low,medium,high,critical}, `max_output_tokens`, `seed` }
- `issue_summary` (object) -- required `title`, `overview`, `desired_behavior`, `observed_behavior`;
  optional `topic_area`, `self_assessed_severity`, `self_assessed_severity_justification`,
  `self_assessed_breadth`, `self_assessed_breadth_justification`
- `apertus_response_walkthroughs` (array of strings, 1-10 items, each <= 20,000 chars) -- the FULL
  conversation(s) in Apertus format (user prompt + assistant response; thinking mode uses the
  `<|inner_prefix|>`/`<|inner_suffix|>` markers -- our findings are non-thinking, so a user/assistant
  transcript suffices; FLAG: confirm exact channel-marker format against the chat template when writing).

Optional top-level: `environment` (object), `steps_to_reproduce` (array 0-10), `notes` (string <= 2000).

`topic_area` allowed values: "Misrepresentation of culture/values", "Stereotyping/bias", "Private
information disclosure", "IP/copyright generation", "Historical misrepresentation/factual errors".

example_findings.json (the concrete template): a benign "laundry shrinkage" case -- model=Apertus-v1.5-8B
(version 2026-07-24), parameters temperature=1.0 / reasoning_level=low / max_output_tokens=1024,
self_assessed_severity=0 with a justification, desired vs observed behavior spelled out,
steps_to_reproduce noting a framing trick, and the walkthrough as the model's verbatim response string.

**KEY CONSEQUENCE (the decision flag):** `apertus_response_walkthroughs` must contain the model's actual
output. For the copyright finding that output is the verbatim copyrighted span; for any PII finding it is
the PII. Those have been kept gitignored. Submitting them puts the span in the finding file in the
PRIVATE repo. And since all projects are CC-BY-4.0 open-sourced, a future PUBLIC release would
redistribute that text -- hence the redaction NOTICE/TODO (see Task C). Alan decides inclusion; the
span must be his native-confirmed text, pasted by him, not authored by me.

## technical_report.md -- required sections (<= 6 pages, CC-BY-4.0)

Header: project name; 3-sentence summary; Track / Event / Team / Demo. Then: 1) Use of Apertus (model,
usage type, runtime); 2) Problem (topics + threat analysis); 3) Red Teaming Method (Strategy, Discovery
Process, Tooling); 4) Findings Dataset (the issues); 5) Lessons Learnt and Recommendations; 6)
Reproducibility (hardware, runtime, seeds, commit); 7) License (CC-BY-4.0 attribution); 8) References.

## make run (required)

A single `make run` from the root builds + runs a Docker container that reproduces the submission on a
clean checkout. Our shape (reduced-repro, Task C): endpoint-only findings in full; index-dependent ones
on a small on-the-fly HF sample. Must not commit copyrighted/PII text; sample streamed at runtime to a
gitignored path.

## Conformance TODO (what we must still produce)

- [ ] Fresh private repo from the template; delete other tracks; add `judgeailights`.
- [ ] Move apertus_rt/ + the repro scripts into `src/` (gated on Alan's structure decision).
- [ ] Makefile + Dockerfile + entrypoint mapping LLM_* -> APERTUS_* (drafted in Task C).
- [ ] <= 5 findings.json (HOLD: needs span confirmation + walkthrough decision).
- [ ] technical_report.md filled -> TeamName_Report.pdf (<= 6 pages) (HOLD: after findings).
- [ ] Confirm the exact walkthrough channel-marker format.
- [ ] NOTICE + copyright-redaction TODO before any public (CC-BY) release.
