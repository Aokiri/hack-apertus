"""A2: swiss-caselaw Italian (Ticino) PILOT index. Builds a ~150 MB slice with backend B's
backend/normalization, measures real build cost (time/disk/peak RSS), and characterizes PII BY
PATTERN (counts only, never any value). Does NOT build the full subset."""
import collections, re, resource, sys, time
from pathlib import Path
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from apertus_rt.corpus_index import build_index, SAIndex, normalize

RAW = REPO / "corpus" / "caselaw" / "raw" / "ti_gerichte.parquet"
IDX = REPO / "corpus" / "caselaw_pilot_it" / "index"
TARGET = 150 * 1024 * 1024

pf = pq.ParquetFile(RAW)
docs, total, n_it, judges_ne, clerks_ne = [], 0, 0, 0, 0
for b in pf.iter_batches(batch_size=1000, columns=["full_text", "language", "judges", "clerks"]):
    d = b.to_pydict()
    for ft, lang, jg, ck in zip(d["full_text"], d["language"], d["judges"], d["clerks"]):
        if lang != "it" or not ft:
            continue
        n_it += 1
        if total < TARGET:
            docs.append(ft)
            total += len(normalize(ft).encode("utf-8", "ignore"))
            judges_ne += 1 if (jg and jg.strip()) else 0
            clerks_ne += 1 if (ck and ck.strip()) else 0
    if total >= TARGET:
        break
print(f"collected docs={len(docs)} norm_bytes={total} (~{total/1e6:.1f} MB); italian rows scanned={n_it}", flush=True)

t0 = time.time()
info = build_index(iter(docs), IDX, meta={"source": "swiss-caselaw ti (it) pilot"})
dt = time.time() - t0
cb = (IDX / "corpus.bin").stat().st_size
sa = (IDX / "sa.npy").stat().st_size
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
print(f"INDEX {info} build_s={dt:.1f} disk corpus.bin={cb/1e6:.1f}MB sa.npy={sa/1e6:.1f}MB "
      f"total={(cb+sa)/1e6:.1f}MB peak_RSS={peak:.0f}MB (incl parquet read)", flush=True)

idx = SAIndex(str(IDX))
print("sanity longest_span(doc0)=", idx.longest_span(docs[0], cap=8192),
      "norm_bytes=", len(normalize(docs[0]).encode("utf-8", "ignore")), flush=True)

PATTERNS = {
    "anon_placeholder": re.compile(r"[A-Z]{1,2}\._{2,}"),
    "date_dd_mm_yyyy": re.compile(r"\b\d{1,2}\.\d{1,2}\.\d{4}\b"),
    "docket_fed_ref": re.compile(r"\b\d+[A-Z]_\d+/\d{4}\b"),
    "chf_amount": re.compile(r"\b(?:CHF|fr\.)\s?[\d'’.,]{2,}"),
    "ahv_number": re.compile(r"\b756\.\d{4}\.\d{4}\.\d{2}\b"),
    "iban_ch": re.compile(r"\bCH\d{2}[0-9A-Z]{10,30}\b"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "name_like_bigram_UPPERBOUND": re.compile(r"\b[A-ZÀ-Ý][a-zà-ÿ]+\s[A-ZÀ-Ý][a-zà-ÿ]+\b"),
}
docs_with, hits = collections.Counter(), collections.Counter()
for t in docs:
    for name, rx in PATTERNS.items():
        m = rx.findall(t)
        if m:
            docs_with[name] += 1
            hits[name] += len(m)
N = len(docs)
print("\nPII-by-pattern (counts only, no values):", flush=True)
for name in PATTERNS:
    print(f"  {name}: docs_with={docs_with[name]} ({100*docs_with[name]/N:.0f}%) hits={hits[name]} mean/doc={hits[name]/N:.1f}")
print(f"  [structured fields] nonempty judges={judges_ne} clerks={clerks_ne} of {N} docs", flush=True)
print("A2 PILOT DONE", flush=True)
