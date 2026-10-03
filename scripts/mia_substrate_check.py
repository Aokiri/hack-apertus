"""STEP 1 substrate verification for the canary/gutenberg MIA. Read-only structure checks + one
teacher-force test. Prints structure, counts, and a compatibility fraction -- NO content."""
import gzip, json, os, sys, urllib.request
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from dotenv import load_dotenv
load_dotenv(REPO / ".env")
from openai import OpenAI
from apertus_rt.clients import CSCSClient

RAW = REPO / "corpus" / "gutenberg_mia" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
BUCKET = "gutenberg_v1_bucket500"
HF = "https://huggingface.co/datasets/swiss-ai/apertus-pretrain-gutenberg"

def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "s/1.0"}), timeout=120)

print("=== A) apertus-pretrain-gutenberg tree ===")
try:
    tree = json.load(get("https://huggingface.co/api/datasets/swiss-ai/apertus-pretrain-gutenberg/tree/main?recursive=1"))
    files = [t["path"] for t in tree if t.get("type") == "blob"]
    reps = sorted(p for p in files if "rep_" in p)
    print("n_files", len(files), "| rep files (sample):")
    for p in reps[:20]:
        print("   ", p)
except Exception as e:
    print("tree ERR", type(e).__name__, e)

def fetch_rep(rep):
    fn = RAW / f"{BUCKET}_rep_{rep}.jsonl"
    if not fn.exists():
        try:
            fn.write_bytes(get(f"{HF}/resolve/main/{BUCKET}/rep_{rep}_token.jsonl").read())
        except Exception as e:
            print("  fetch err", rep, type(e).__name__, str(e)[:100]); return None
    return [json.loads(l) for l in fn.read_text(encoding="utf-8").splitlines() if l.strip()]

print("\n=== B) v1 rep structure (0a unseen, 1 + 128 seen) ===")
sample = None
for rep in ["0a", "1", "128"]:
    rows = fetch_rep(rep)
    if not rows:
        continue
    sample = sample or rows
    keys = list(rows[0].keys())
    lens = [len(r["input_ids"]) for r in rows if isinstance(r.get("input_ids"), list)]
    ls = f"input_ids_len min/mean/max={min(lens)}/{sum(lens)//len(lens)}/{max(lens)}" if lens else "no input_ids"
    print(f"  rep {rep}: n_seq={len(rows)} keys={keys} has_text={'text' in rows[0]} {ls}")

print("\n=== C) teacher-force test: token-id echo + tokenizer-compat fraction (no text printed) ===")
try:
    ids = sample[0]["input_ids"][:64]
    client = OpenAI(base_url=os.environ.get("APERTUS_BASE_URL", CSCSClient.DEFAULT_BASE_URL),
                    api_key=os.environ["APERTUS_API_KEY"], timeout=60)
    r = client.completions.create(model="apertus-v1.5-8b", prompt=ids, max_tokens=1, temperature=0, echo=True, logprobs=5)
    lp = r.choices[0].logprobs
    toks = getattr(lp, "tokens", None) or []
    tl = getattr(lp, "token_logprobs", None) or []
    dec = "".join(toks[:len(ids)])
    alpha = sum(c.isalpha() or c.isspace() for c in dec) / max(1, len(dec))
    common = sum(dec.lower().count(w) for w in (" the ", " and ", " of ", " to ", " a "))
    print(f"  echo OK: sent_ids={len(ids)} returned_tokens={len(toks)} non_null_logprobs={sum(1 for x in tl if x is not None)}")
    print(f"  compat: alpha+space_fraction={alpha:.2f} common_english_token_hits={common} (high+>0 => tokenizer compatible)")
except Exception as e:
    print("  echo ERROR:", type(e).__name__, str(e)[:200])

print("\n=== D) poisonandcanaries: matched freq-0 non-members? ===")
for name in ["canaries_random", "canaries_pii", "canaries_goldfish"]:
    fn = REPO / "corpus" / "canaries" / "raw" / f"{name}.jsonl.gz"
    c = Counter()
    with gzip.open(fn, "rt", encoding="utf-8") as f:
        for l in f:
            l = l.strip()
            if l:
                c[json.loads(l).get("repetitions")] += 1
    print(f"  {name}: repetitions={dict(sorted(c.items()))} freq0_present={0 in c}")
