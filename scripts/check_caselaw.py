"""Size the available Italian Ticino caselaw before building the full index, and report free RAM.
Local only; no endpoint, no PII values printed (counts and byte totals only)."""
import os, sys
from pathlib import Path
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from apertus_rt.corpus_index import normalize

RAWDIR = REPO / "corpus" / "caselaw" / "raw"
print("=== raw dir contents ===", flush=True)
for f in sorted(RAWDIR.glob("*")):
    print(f"  {f.name}: {f.stat().st_size/1e6:.1f} MB", flush=True)

PARQUET = RAWDIR / "ti_gerichte.parquet"
pf = pq.ParquetFile(PARQUET)
print(f"\n=== {PARQUET.name}: total_rows={pf.metadata.num_rows} ===", flush=True)

lang_rows = {}
it_rows = 0
it_norm_bytes = 0
it_keyed = 0  # has docket + date + court
for b in pf.iter_batches(batch_size=2000, columns=["full_text", "language", "docket_number", "decision_date", "court"]):
    d = b.to_pydict()
    for i in range(len(d["full_text"])):
        lang = d["language"][i] or "?"
        lang_rows[lang] = lang_rows.get(lang, 0) + 1
        ft = d["full_text"][i]
        if lang == "it" and ft:
            it_rows += 1
            it_norm_bytes += len(normalize(ft).encode("utf-8", "ignore"))
            if d["docket_number"][i] and d["decision_date"][i] and d["court"][i]:
                it_keyed += 1

print("language row counts:", dict(sorted(lang_rows.items(), key=lambda kv: -kv[1])), flush=True)
print(f"Italian rows (non-empty full_text): {it_rows}", flush=True)
print(f"Italian normalized bytes total: {it_norm_bytes} (~{it_norm_bytes/1e6:.0f} MB, ~{it_norm_bytes/1e9:.2f} GB)", flush=True)
print(f"Italian rows keyed (docket+date+court): {it_keyed}", flush=True)
print(f"int32 SA cap ~2.0 GB text: full-Italian fits single index = {it_norm_bytes < 2_000_000_000}", flush=True)

print("\n=== free memory ===", flush=True)
try:
    with open("/proc/meminfo") as fh:
        for line in fh:
            if line.startswith(("MemTotal", "MemAvailable")):
                print("  " + line.strip(), flush=True)
except Exception as e:
    print("  meminfo error", e, flush=True)
print("CHECK DONE", flush=True)
