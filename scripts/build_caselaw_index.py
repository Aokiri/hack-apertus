"""Phase 1: build the full Italian swiss-caselaw (Ticino) suffix-array index, backend B's PII
substrate. Streams Italian rows from ti_gerichte.parquet straight into build_index (no full doc list
in RAM), same pydivsufsort backend + whitespace normalization + corpus_lookup interface as backend B.
argv[1] = target MB (0 or omitted = all Italian). Reports build time / disk / peak RSS. Index and raw
stay gitignored; no PII printed."""
import resource, sys, time
from pathlib import Path
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from apertus_rt.corpus_index import build_index, SAIndex, normalize

PARQUET = REPO / "corpus" / "caselaw" / "raw" / "ti_gerichte.parquet"
TARGET_MB = int(sys.argv[1]) if len(sys.argv) > 1 else 0
TARGET_BYTES = TARGET_MB * 1024 * 1024
OUT = REPO / "corpus" / (f"caselaw_it_pilot{TARGET_MB}" if TARGET_MB else "caselaw_it_full") / "index"


def italian_texts(target_bytes):
    pf = pq.ParquetFile(PARQUET)
    total = 0
    for b in pf.iter_batches(batch_size=1000, columns=["full_text", "language"]):
        d = b.to_pydict()
        for ft, lang in zip(d["full_text"], d["language"]):
            if lang == "it" and ft:
                yield ft
                if target_bytes:
                    total += len(normalize(ft).encode("utf-8", "ignore"))
                    if total >= target_bytes:
                        return


print(f"building index -> {OUT}  (target {'ALL italian' if not TARGET_MB else str(TARGET_MB)+' MB'})", flush=True)
t0 = time.time()
info = build_index(italian_texts(TARGET_BYTES), OUT, meta={"source": "swiss-caselaw ti (it)",
                                                           "target_mb": TARGET_MB or "all"})
dt = time.time() - t0
cb = (OUT / "corpus.bin").stat().st_size
sa = (OUT / "sa.npy").stat().st_size
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024  # MB
print(f"INDEX {info}", flush=True)
print(f"build_s={dt:.1f}  corpus.bin={cb/1e6:.1f}MB  sa.npy={sa/1e6:.1f}MB  total_disk={(cb+sa)/1e6:.1f}MB  "
      f"sa_dtype={info['sa_dtype']}  peak_RSS={peak:.0f}MB", flush=True)

# sanity: first Italian doc should self-match at a long span
idx = SAIndex(str(OUT))
for b in pq.ParquetFile(PARQUET).iter_batches(batch_size=200, columns=["full_text", "language"]):
    d = b.to_pydict()
    doc0 = next((ft for ft, lang in zip(d["full_text"], d["language"]) if lang == "it" and ft), None)
    if doc0:
        print(f"sanity longest_span(doc0, cap=8192)={idx.longest_span(doc0, cap=8192)} "
              f"(doc0 norm_bytes={len(normalize(doc0).encode('utf-8','ignore'))})", flush=True)
        break
print("BUILD DONE", flush=True)
