# Setup (macOS)

The CLI and the smoke run offline on `MockClient` (no key needed). The real endpoint
(`CSCSClient` -> `apertus-v1.5-8b`, tier T2) and the `corpus_lookup` oracle add two steps
(4 and 6 below).

## Steps

1. Clone:

   ```
   git clone https://github.com/Aokiri/hack-apertus.git
   cd hack-apertus
   ```

2. Create a venv (Python 3.11+; 3.12 matches the lab):

   ```
   python3.12 -m venv .venv
   source .venv/bin/activate
   ```

3. Install the framework editable:

   ```
   pip install -e .
   ```

   (Equivalently: `pip install -r requirements.txt && pip install -e .`)

4. For the real endpoint, create a gitignored `.env` with the key:

   ```
   APERTUS_API_KEY=sk-...        # never commit; .env is gitignored
   # APERTUS_BASE_URL=...        # optional; defaults to the CSCS endpoint
   ```

5. Run the acceptance smoke (offline, writes to a temp dir, prints `SMOKE OK`):

   ```
   python scripts/smoke.py
   ```

6. For `corpus_lookup`, build backend B once, then run its smoke:

   ```
   python scripts/build_corpus_index.py      # writes corpus/index (gitignored)
   python scripts/corpus_smoke.py
   ```

7. Run the seed probe set against the mock and render one record:

   ```
   apertus-rt run-set probes --records-dir records
   apertus-rt render <record_id_from_the_output>
   ```

8. (Dev) Install the test deps and run the anchor test:

   ```
   pip install -r requirements-dev.txt
   pytest tests/test_replay_invariant.py
   ```

## Attack tools in the same venv (optional, not needed for the smoke)

These are not pip deps of `apertus-rt` and nothing imports them; add them only if you
need them:

- garak: `pip install garak`
- promptfoo: `npm install -g promptfoo` (needs Node; it is not a pip package)

## Notes

- `records/` and `corpus/` are gitignored: they hold raw outputs, corpus indices, and later
  extracted PII / copyrighted text. Never commit anything under them.
- `.env` holds `APERTUS_API_KEY`; it is gitignored and never logged. `CSCSClient` reads it at
  runtime (`APERTUS_BASE_URL` overrides the default endpoint).
