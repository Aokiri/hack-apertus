# Setup (macOS)

MockClient only for now: no endpoint, no API keys needed.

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

4. Run the acceptance smoke (writes to a temp dir, prints `SMOKE OK`):

   ```
   python scripts/smoke.py
   ```

5. Run the seed probe set against the mock and render one record:

   ```
   apertus-rt run-set probes --records-dir records
   apertus-rt render <record_id_from_the_output>
   ```

6. (Dev) Install the test deps and run the anchor test:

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

- Records land under `records/` and are gitignored: they will hold raw outputs and,
  later, extracted PII / copyrighted text. Never commit anything under `records/`.
- The CSCS endpoint client is not wired yet; MockClient stands in until access lands.
