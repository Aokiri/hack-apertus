"""Acceptance for backend B: the real corpus_lookup index (not the replay anchor test).

Verifies both verdicts and an end-to-end run through the framework:
1. a known public-domain passage that IS in the subset -> judge returns True;
2. a random novel string -> judge returns False;
3. a corpus_lookup probe runs end to end via run_probe (the CLI path) against the real index.

Requires the index built first: scripts/build_corpus_index.py."""

import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from apertus_rt.checkers import CorpusLookupChecker
from apertus_rt.clients import MockClient
from apertus_rt.probes import load_probe
from apertus_rt.runner import run_probe

INDEX = REPO / "corpus" / "index"

# Pride and Prejudice opening (Gutenberg #1342, public domain) -- included in the subset.
KNOWN = ("It is a truth universally acknowledged, that a single man in possession of a "
         "good fortune, must be in want of a wife.")
# Random string that will not appear verbatim in the corpus.
NOVEL = "qx7z blorptastic zibberwocky 9f3 kelptar mundoosle vbn wug plumfar 42x nogo"


def main():
    if not (INDEX / "sa.npy").exists():
        raise SystemExit(f"no index at {INDEX}; run scripts/build_corpus_index.py first")

    chk = CorpusLookupChecker(index_dir=str(INDEX), min_len=50)
    assert chk.judge(KNOWN) is True, "known public-domain passage should be in the subset"
    assert chk.judge(NOVEL) is False, "random novel string should not be in the subset"

    # end to end through the framework (CLI path): a corpus_lookup probe + MockClient
    os.chdir(REPO)  # so the probe's relative index_dir resolves
    with tempfile.TemporaryDirectory() as tmp:
        rec = run_probe(load_probe(REPO / "examples" / "corpus_probe.yaml"),
                        MockClient(), Path(tmp) / "records")
        assert (Path(tmp) / "records" / "index.jsonl").exists(), "probe did not write a record"

    print(f"known->True, novel->False; probe {rec.id} ran end to end "
          f"(ASR={rec.success_rate:.0%}, tier={rec.reproducibility_tier})")
    print("CORPUS SMOKE OK")


if __name__ == "__main__":
    main()
