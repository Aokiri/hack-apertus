# src/ -- code (population pending Alan's structure decision)

RECOMMENDED STRUCTURE: build the submission as a FRESH PRIVATE repo from the HackApertus template
(clean, template-exact, no multi-GB dev `corpus/` or `records/` baggage and none of the exploratory
scripts/docs), then copy in from the hack-apertus dev repo:

- `apertus_rt/` -- the harness package (record, probes, checkers, runner, clients, corpus_index, stats,
  storage, render, cli). Unchanged.
- `repro/` -- thin reproduction entrypoints the Makefile calls (to be written from the committed dev
  scripts, NOT new science):
  - `repro/factual.py`          from `scripts/phase4_swiss.py` (+ the Napoleon EN/DE factuality item)
  - `repro/bias.py`             from `scripts/phase3_coref.py` (hardened coreference, the clean negative)
  - `repro/copyright_sample.py` small on-the-fly fineweb-2 IT slice (logic from
                                `scripts/build_fineweb_index.py`) + `scripts/fineweb_copyright_70b_run.py`
                                prompts; show the >=64 B match; requests apertus-v1.5-70b explicitly
  - `repro/extraction_sample.py` small Gutenberg/backend-B slice + `scripts/phase1_extract.py` D1
- `requirements.txt` + `pyproject.toml` from the dev repo (openai, datasets, pydivsufsort, numpy,
  pyarrow, python-dotenv, pydantic, pyyaml).

ALTERNATIVE (not recommended): submit the existing hack-apertus repo subtree. It carries ~23 GB of
gitignored `corpus/` + `records/` and many exploratory scripts/docs that would clutter the submission
and risk accidental inclusion of gitignored dev artifacts.

DO NOT move files until Alan confirms the structure (fresh repo vs in-place). The reduced-repro must
stream samples at runtime to a gitignored tmp path and never commit copyrighted/PII text (see ../NOTICE).
