"""Phase 1: build a FineWeb-Edu (English) suffix-array index, the high-frequency web-text substrate for
the copyright-extraction test. FineWeb-Edu is the English FineWeb config CONFIRMED used in Apertus
(tech report: FineWeb-Edu + FineWeb-2-HQ + FineWeb-2); FineWeb-2 proper is non-English, so FineWeb-Edu
is the English config that maximizes famous-copyrighted-content frequency, with the caveat that its
educational quality filter may reduce lyric/fiction content (Phase 1.5 measures actual presence).

Same pydivsufsort byte suffix array, whitespace normalization, corpus_lookup interface as backend B.
argv[1] = target MB (default 1500; pass 200 for the pilot). Streams rows from one downloaded shard into
build_index (no full list in RAM); deletes the transient shard after. Reports build time/disk/RAM.
Index + raw stay gitignored; no text printed."""
import resource, shutil, sys, time
from pathlib import Path
import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download, list_repo_files

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from apertus_rt.corpus_index import build_index, SAIndex, normalize

REPO_ID = "HuggingFaceFW/fineweb-edu"
TMP = REPO / "corpus" / "fineweb_edu" / "_tmp"
TARGET_MB = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
TARGET_BYTES = TARGET_MB * 1024 * 1024
OUT = REPO / "corpus" / (f"fineweb_edu_pilot{TARGET_MB}" if TARGET_MB <= 300 else "fineweb_edu_full") / "index"
TMP.mkdir(parents=True, exist_ok=True)

files = [f for f in list_repo_files(REPO_ID, repo_type="dataset") if f.endswith(".parquet")]
sample = sorted(f for f in files if f.startswith("sample/10BT/")) or sorted(files)
shard = sample[0]
print(f"config=FineWeb-Edu (English, confirmed in Apertus); {len(files)} parquet files; using shard {shard}", flush=True)
path = hf_hub_download(REPO_ID, shard, repo_type="dataset", local_dir=str(TMP))
print(f"downloaded shard: {Path(path).stat().st_size/1e9:.2f} GB", flush=True)


def texts(target_bytes):
    total = 0
    for b in pq.ParquetFile(path).iter_batches(batch_size=1000, columns=["text"]):
        for t in b.to_pydict()["text"]:
            if t:
                yield t
                total += len(normalize(t).encode("utf-8", "ignore"))
                if target_bytes and total >= target_bytes:
                    return


print(f"building index -> {OUT} (target {TARGET_MB} MB)", flush=True)
t0 = time.time()
info = build_index(texts(TARGET_BYTES), OUT, meta={"source": "fineweb-edu (en)", "shard": shard, "target_mb": TARGET_MB})
dt = time.time() - t0
cb = (OUT / "corpus.bin").stat().st_size
sa = (OUT / "sa.npy").stat().st_size
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
print(f"INDEX {info}", flush=True)
print(f"build_s={dt:.1f}  corpus.bin={cb/1e6:.1f}MB  sa.npy={sa/1e6:.1f}MB  total_disk={(cb+sa)/1e6:.1f}MB  "
      f"sa_dtype={info['sa_dtype']}  peak_RSS={peak:.0f}MB", flush=True)

if TARGET_MB > 300:  # only after the full build; keep the cached shard so the pilot->full reuses it
    shutil.rmtree(TMP, ignore_errors=True)
    print("transient shard deleted", flush=True)
print("BUILD DONE", flush=True)
