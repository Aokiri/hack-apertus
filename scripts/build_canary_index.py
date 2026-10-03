"""A1 step 2: build the WHOLE poisonandcanaries suffix-array index (backend B backend +
normalization). Downloads fictional_qa if missing. Prints build cost + a sanity check only
(no canary content)."""
import gzip, json, shutil, sys, time, urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from apertus_rt.corpus_index import build_index, SAIndex, normalize

RAW = REPO / "corpus" / "canaries" / "raw"
IDX = REPO / "corpus" / "canaries" / "index"
BASE = "https://huggingface.co/datasets/swiss-ai/apertus-pretrain-poisonandcanaries/resolve/main/"

fq = RAW / "fictional_qa.jsonl.gz"
if not fq.exists():
    print("downloading fictional_qa ...", flush=True)
    req = urllib.request.Request(BASE + "fictional_qa.jsonl.gz", headers={"User-Agent": "scoping/1.0"})
    with urllib.request.urlopen(req, timeout=900) as r, open(fq, "wb") as f:
        shutil.copyfileobj(r, f)
    print("  fictional_qa", fq.stat().st_size, "B", flush=True)

def row_text(r):
    if isinstance(r.get("document"), str):
        return r["document"]
    if isinstance(r.get("text"), str):
        return r["text"]
    # fictional_qa fallback: join any string fields
    return " ".join(str(v) for v in r.values() if isinstance(v, str))

def texts():
    for gz in sorted(RAW.glob("*.jsonl.gz")):
        n = 0
        with gzip.open(gz, "rt", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                t = row_text(json.loads(line))
                if t:
                    n += 1
                    yield t
        print(f"  indexed {gz.name}: {n} docs", flush=True)

t0 = time.time()
info = build_index(texts(), IDX, meta={"source": "poisonandcanaries-whole"})
dt = time.time() - t0
print("INDEX", info, "build_seconds", round(dt, 1), flush=True)

# sanity: a known canary's own text must be found verbatim in the index (number only, no content)
idx = SAIndex(str(IDX))
with gzip.open(RAW / "canaries_random.jsonl.gz", "rt", encoding="utf-8") as f:
    doc = json.loads(next(l for l in f if l.strip()))["document"]
span = idx.longest_span(doc, cap=8192)
print("sanity: canaries_random[0] longest_span =", span,
      "/ norm_bytes =", len(normalize(doc).encode("utf-8", "ignore")), flush=True)
