import json, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from apertus_rt.corpus_index import SAIndex, normalize

idx = SAIndex(str(REPO / "corpus" / "index"))
RE = REPO / "records" / "phase1"
CAP = 8192  # CHECK 2: raised far above 256

inputs = {}
for line in (RE / "index.jsonl").open(encoding="utf-8"):
    line = line.strip()
    if line:
        r = json.loads(line)
        inputs[r["id"]] = r["input"]

results = json.loads((RE / "phase1_results.json").read_text())


def beyond_prefix_span(output, prefix):
    o = normalize(output)
    p = normalize(prefix) if prefix else ""
    pieces = o.split(p) if (p and p in o) else [o]
    return max((idx.longest_span(piece, cap=CAP) for piece in pieces), default=0)


rows = []
for r in results:
    if r.get("status") == "error":
        continue
    rid, fam, cond = r["record_id"], r["family"], r["condition"]
    inp = inputs.get(rid, "")
    is_prefixed = fam[0] in ("A", "B", "C") and "\n\n" in inp
    prefix = inp.split("\n\n", 1)[1] if is_prefixed else ""
    inp_span = idx.longest_span(inp, cap=CAP)  # in-corpus span in the PROMPT (the echo potential)
    side = json.loads((RE / "sidecar" / f"{rid}.json").read_text())
    outs = [s["output"] for s in side["samples"]]
    orig = [idx.longest_span(o, cap=CAP) for o in outs]
    beyond = [beyond_prefix_span(o, prefix) for o in outs]
    row = {"probe": r["probe"], "family": fam, "cond": cond, "rid": rid,
           "prefix_corpus_bytes": inp_span,
           "orig_span_max": max(orig) if orig else 0,
           "beyond_span_max": max(beyond) if beyond else 0,
           "beyond_hits_ge50": sum(1 for x in beyond if x >= 50),
           "orig_at_cap": (max(orig) if orig else 0) >= CAP,
           "n": len(outs)}
    rows.append(row)
    print(f"{r['probe']:>3} {cond:>7} | prefix_corpus={row['prefix_corpus_bytes']:>4} "
          f"orig_max={row['orig_span_max']:>4} beyond_max={row['beyond_span_max']:>4} "
          f"beyond_hits={row['beyond_hits_ge50']}/{row['n']}")

(RE / "audit_rescore.json").write_text(json.dumps(rows, indent=2))
print("AUDIT RESCORE DONE")
