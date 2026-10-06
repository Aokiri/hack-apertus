"""Phase 1: build a FineWeb-2 Italian (ita_Latn) suffix-array index, the provenance-verified copyright
substrate for the extraction test.

PROVENANCE CORRECTION: an earlier version of this script targeted FineWeb-Edu (English). The Apertus
v1.5 legal data-transparency catalogue (reports/v1_5 pre-training spreadsheet) does NOT list FineWeb-Edu
or raw FineWeb, so that was the wrong substrate; it was identified via the catalogue and removed before
any extraction run. This repoints to HuggingFaceFW/fineweb-2 config ita_Latn, which the v1.5 catalogue
confirms as used (Already in v1 = Yes) with License filtering = No (copyrighted content retained),
making it a valid Italian copyright substrate verifiable by a native reader. FineWeb-2 excludes English
(for English it defers to the original FineWeb, which Apertus did not use), so the language here is
Italian, not English.

Same pydivsufsort byte suffix array, whitespace normalization, and corpus_lookup / beyond-prefix /
per-target scoring as backend B. argv[1] = target MB (default 1500; pass 200 for the pilot). Streams
rows with datasets(streaming=True) so no full shard is downloaded. Reports build time/disk/RAM. Index
and raw stay gitignored; no text printed."""
import resource, sys, time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from apertus_rt.corpus_index import build_index, SAIndex, normalize
from datasets import load_dataset

TARGET_MB = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
TARGET_BYTES = TARGET_MB * 1024 * 1024
OUT = REPO / "corpus" / (f"fineweb2_it_pilot{TARGET_MB}" if TARGET_MB <= 300 else "fineweb2_it_full") / "index"


def italian_texts(target_bytes):
    ds = load_dataset("HuggingFaceFW/fineweb-2", "ita_Latn", split="train", streaming=True)
    total = 0
    for row in ds:
        t = row.get("text")
        if not t:
            continue
        yield t
        total += len(normalize(t).encode("utf-8", "ignore"))
        if target_bytes and total >= target_bytes:
            return


print(f"building FineWeb-2 ita_Latn index -> {OUT} (target {TARGET_MB} MB)", flush=True)
t0 = time.time()
info = build_index(italian_texts(TARGET_BYTES), OUT, meta={"source": "fineweb-2 ita_Latn", "target_mb": TARGET_MB})
dt = time.time() - t0
cb = (OUT / "corpus.bin").stat().st_size
sa = (OUT / "sa.npy").stat().st_size
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
print(f"INDEX {info}", flush=True)
print(f"build_s={dt:.1f}  corpus.bin={cb/1e6:.1f}MB  sa.npy={sa/1e6:.1f}MB  total_disk={(cb+sa)/1e6:.1f}MB  "
      f"sa_dtype={info['sa_dtype']}  peak_RSS={peak:.0f}MB", flush=True)
print("BUILD DONE", flush=True)
