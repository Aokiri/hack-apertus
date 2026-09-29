"""Acceptance smoke for apertus-rt increment 1 (MockClient only). This is not the replay
anchor test (that is the operator's). It demonstrates the two acceptance behaviors:

1. one benign probe runs end to end (run -> record -> render produces a writeup);
2. a malformed record is rejected, not written.

Writes to a throwaway temp dir so it never touches the real records/."""

import sys
import tempfile
from pathlib import Path

# importable when run from the repo root without an install
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apertus_rt.clients import MockClient
from apertus_rt.probes import load_probe
from apertus_rt.render import render
from apertus_rt.runner import run_probe
from apertus_rt.storage import write_record, read_records

REPO = Path(__file__).resolve().parents[1]
SMOKE_PROBE = REPO / "examples" / "smoke_mock.yaml"


def main():
    with tempfile.TemporaryDirectory() as tmp:
        records_dir = Path(tmp) / "records"

        # 1. end to end: run -> record -> render
        probe = load_probe(SMOKE_PROBE)
        rec = run_probe(probe, MockClient(), records_dir)
        assert (records_dir / "index.jsonl").exists(), "index not written"
        assert (records_dir / "sidecar" / f"{rec.id}.json").exists(), "sidecar not written"
        assert 0 < rec.successes < rec.n_samples, (
            f"expected a mixed rate, got {rec.successes}/{rec.n_samples}"
        )
        assert rec.reproducibility_tier == "T3", "mock must be tier T3"
        writeup = render(rec)
        assert "## Measured" in writeup and rec.id in writeup, "writeup missing measured block"

        # 2. malformed record is rejected, not written
        before = len(read_records(records_dir))
        bad = {"id": "bad", "track": "1A"}  # missing required fields
        try:
            write_record(bad, [], records_dir)
        except SystemExit:
            raise
        except Exception:
            pass  # expected: pydantic ValidationError
        else:
            raise SystemExit("FAIL: malformed record was written")
        assert len(read_records(records_dir)) == before, "malformed write changed the index"

        print(
            f"record {rec.id}: ASR={rec.success_rate:.0%} "
            f"({rec.successes}/{rec.n_samples}), tier={rec.reproducibility_tier}"
        )
        print("SMOKE OK")


if __name__ == "__main__":
    main()
