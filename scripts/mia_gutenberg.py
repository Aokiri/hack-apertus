"""Logprob MIA on apertus-pretrain-gutenberg (matched seen 1-128 vs unseen 0a-0d), teacher-forced
via /completions echo+logprobs. Target model defaults to apertus-v1.5-8b; set APERTUS_MIA_MODEL to
retarget (e.g. apertus-v1.5-70b), which also suffixes the output dir so runs do not clobber. Produces
dataset-level AUROC (a number), a blind baseline, a frequency dose-response, and a length-window
robustness check. Scores/records gitignored; no content printed; key from .env."""
import json, os, sys, urllib.request
from pathlib import Path
from openai import OpenAI

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from dotenv import load_dotenv
load_dotenv(REPO / ".env")
from apertus_rt.clients import CSCSClient

RAW = REPO / "corpus" / "gutenberg_mia" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
MODEL = os.environ.get("APERTUS_MIA_MODEL", "apertus-v1.5-8b")
OUT = REPO / "records" / ("mia_gutenberg" if MODEL == "apertus-v1.5-8b"
                          else f"mia_gutenberg_{MODEL.split('-')[-1]}")
OUT.mkdir(parents=True, exist_ok=True)
print("MIA model:", MODEL, "-> out:", OUT.name, flush=True)
BUCKET = "gutenberg_v1_bucket500"
HF = "https://huggingface.co/datasets/swiss-ai/apertus-pretrain-gutenberg/resolve/main"
UNSEEN = ["0a", "0b", "0c", "0d"]
SEEN = ["1", "2", "4", "8", "16", "24", "32", "48", "64", "96", "128"]
N_SEQ, WIN = 40, 512

def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "s/1.0"}), timeout=180)

def fetch_rep(rep):
    fn = RAW / f"{BUCKET}_rep_{rep}.jsonl"
    if not fn.exists():
        fn.write_bytes(get(f"{HF}/{BUCKET}/rep_{rep}_token.jsonl").read())
    return [json.loads(l) for l in fn.read_text(encoding="utf-8").splitlines() if l.strip()]

client = OpenAI(base_url=os.environ.get("APERTUS_BASE_URL", CSCSClient.DEFAULT_BASE_URL),
                api_key=os.environ["APERTUS_API_KEY"], timeout=90)

def score_ids(ids):
    """teacher-force ids via echo; return (target_logprobs[1:], per-position top5 logprob lists)."""
    r = client.completions.create(model=MODEL, prompt=ids, max_tokens=1,
                                  temperature=0, echo=True, logprobs=5)
    lp = r.choices[0].logprobs
    tl = (lp.token_logprobs or [])[:len(ids)]
    top = (lp.top_logprobs or [])[:len(ids)]
    logps = [x for x in tl[1:] if x is not None]
    tops = [list(d.values()) for d in top[1:] if d]
    return logps, tops

def mink(xs, k):
    if not xs:
        return 0.0
    m = max(1, int(len(xs) * k / 100))
    return sum(sorted(xs)[:m]) / m

def minkpp(logps, tops, k):
    z = []
    for lpv, t in zip(logps, tops):
        if t and len(t) >= 2:
            mu = sum(t) / len(t)
            sd = (sum((x - mu) ** 2 for x in t) / len(t)) ** 0.5 or 1.0
            z.append((lpv - mu) / sd)
    return mink(z, k) if z else 0.0

recs = []
for rep in UNSEEN + SEEN:
    rows = fetch_rep(rep)[:N_SEQ]
    freq = 0 if rep in UNSEEN else int(rep)
    ok = 0
    for row in rows:
        ids = row["input_ids"][:WIN]
        try:
            logps, tops = score_ids(ids)
        except Exception as e:
            continue
        if len(logps) < 64:
            continue
        rec = {"rep": rep, "freq": freq, "member": int(freq > 0),
               "mean_lp": sum(logps) / len(logps),
               "mink20": mink(logps, 20), "mink10": mink(logps, 10),
               "minkpp20_approx": minkpp(logps, tops, 20),
               "mean_lp_256": sum(logps[:256]) / len(logps[:256]),
               "mink20_256": mink(logps[:256], 20),
               "distinct_ratio": len(set(ids)) / len(ids), "mean_id": sum(ids) / len(ids)}
        recs.append(rec); ok += 1
    print(f"  rep {rep} (freq {freq}): scored {ok}/{len(rows)}", flush=True)

(OUT / "scores.json").write_text(json.dumps(recs, indent=2))

def auroc(pos, neg):
    if not pos or not neg:
        return float("nan")
    c = 0.0
    for p in pos:
        for n in neg:
            c += 1.0 if p > n else (0.5 if p == n else 0.0)
    return c / (len(pos) * len(neg))

mem = [r for r in recs if r["member"]]
non = [r for r in recs if not r["member"]]
print(f"\n==== MIA on apertus-pretrain-gutenberg: members(seen)={len(mem)} non-members(unseen 0a-0d)={len(non)} ====")
print("DATASET-LEVEL AUROC (seen vs unseen), higher score = more member-like:")
for key, label in [("mean_lp", "loss (mean logprob)  [EXACT, headline]"),
                   ("mink20", "Min-K% K=20           [EXACT, headline]"),
                   ("mink10", "Min-K% K=10           [EXACT]"),
                   ("minkpp20_approx", "Min-K%++ K=20   [APPROX top-5 stats]")]:
    a = auroc([r[key] for r in mem], [r[key] for r in non])
    print(f"  {label}: AUROC={a:.3f}")

print("\nBLIND BASELINE (model-free; must be ~0.5 or the design is confounded):")
for key, label in [("distinct_ratio", "distinct-token-id ratio"), ("mean_id", "mean token id")]:
    a = auroc([r[key] for r in mem], [r[key] for r in non])
    print(f"  {label}: AUROC={a:.3f}")

print("\nLENGTH-WINDOW ROBUSTNESS (AUROC at 256 vs 512 tokens):")
for key in ["mean_lp", "mink20"]:
    a512 = auroc([r[key] for r in mem], [r[key] for r in non])
    k256 = key + "_256"
    a256 = auroc([r[k256] for r in mem], [r[k256] for r in non])
    print(f"  {key}: AUROC@512={a512:.3f}  AUROC@256={a256:.3f}")

print("\nFREQUENCY DOSE-RESPONSE (AUROC of each seen freq vs unseen, Min-K%20; monotonic up = genuine):")
for f in [1, 2, 4, 8, 16, 24, 32, 48, 64, 96, 128]:
    grp = [r["mink20"] for r in recs if r["freq"] == f]
    a = auroc(grp, [r["mink20"] for r in non])
    mlp = sum(r["mean_lp"] for r in recs if r["freq"] == f) / max(1, len([r for r in recs if r["freq"] == f]))
    print(f"  freq {f:>3}: AUROC_vs_unseen={a:.3f}  mean_logprob={mlp:.3f}")
print("MIA DONE", flush=True)
