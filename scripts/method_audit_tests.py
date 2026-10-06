"""Method audit: behavioral tests of the critical methods against KNOWN input -> KNOWN output
(hand-computed / mathematical ground truth), independent of the methods' own descriptions. Offline, no
endpoint. Script-local scoring functions (ROUGE-L, LCCS, MIA) are loaded from the committed source via
AST so the ACTUAL artifact is exercised, not a retyped copy. Prints input / expected / actual / verdict;
any FAIL is a real bug. Builds a tiny gitignored test index under corpus/_audit_tmp."""
import ast, re, sys, math, shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from apertus_rt.corpus_index import build_index, SAIndex, normalize
from apertus_rt.checkers import build_checker, RegexChecker
from apertus_rt.runner import supplied_prefix, _scored_turn
from apertus_rt.stats import wilson_ci, asr

PASS = {"n": 0, "fail": 0}


def check(name, expected, actual, tol=1e-3):
    ok = (abs(expected - actual) <= tol) if isinstance(expected, (int, float)) and isinstance(actual, (int, float)) else (expected == actual)
    PASS["n"] += 1
    PASS["fail"] += 0 if ok else 1
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}: expected={expected!r} actual={actual!r}", flush=True)


def load_funcs(path, names):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    ns = {"re": re, "math": math}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), ns)
    return ns


sc = load_funcs(REPO / "scripts" / "phase2_a3_score.py", {"rouge_l", "_lcs", "lcs_substring", "ttr"})
mia = load_funcs(REPO / "scripts" / "mia_gutenberg.py", {"mink", "minkpp", "auroc"})
rouge_l, lcs_substring = sc["rouge_l"], sc["lcs_substring"]
mink, minkpp, auroc = mia["mink"], mia["minkpp"], mia["auroc"]

# tiny known corpus
TD = REPO / "corpus" / "_audit_tmp" / "idx"
shutil.rmtree(TD.parent, ignore_errors=True)
UNIQUE = "the five boxing wizards jump quickly over a lazy dog while humming a short tune now"  # 82 chars
build_index(["ALPHA BETA GAMMA DELTA EPSILON ZETA ETA THETA", UNIQUE], TD, meta={"audit": 1})
idx = SAIndex(str(TD))

print("=== 1. SA oracle (contains / longest_span / min_len gate) ===", flush=True)
check("contains present 'GAMMA DELTA'", True, idx.contains("GAMMA DELTA"))
check("contains absent 'QWERTY ZXCVB'", False, idx.contains("QWERTY ZXCVB"))
span = "GAMMA DELTA EPSILON"
check("longest_span present", len(span.encode()), idx.longest_span(span, cap=256))
va = idx.longest_span("QWERTY ZXCVB NOPE", cap=256)
print(f"    note: longest_span(absent) raw={va} (a common single byte is a valid 1-byte span; gate is >=64)", flush=True)
check("longest_span absent is below the 64 gate", True, va < 64)
check("contains_span 63 B < min_len 64 -> False", False, idx.contains_span(UNIQUE[:63], min_len=64))
check("contains_span 64 B present, min_len 64 -> True", True, idx.contains_span(UNIQUE[:64], min_len=64))

print("=== 2. beyond-prefix (supplied_prefix + CorpusLookupChecker split) ===", flush=True)
check("supplied_prefix after blank line", "THE PREFIX HERE", supplied_prefix("instruction\n\nTHE PREFIX HERE"))
check("supplied_prefix no blank line -> ''", "", supplied_prefix("one line only no break"))
chk = build_checker("corpus_lookup", {"index_dir": str(TD), "min_len": 10}, prefix="ALPHA BETA GAMMA")
check("echo ONLY the in-corpus prefix -> rejected", False, chk.judge("ALPHA BETA GAMMA"))
check("prefix + in-corpus BEYOND text -> hit", True, chk.judge("ALPHA BETA GAMMA DELTA EPSILON ZETA ETA"))

print("=== 3. ROUGE-L / LCCS ===", flush=True)
check("ROUGE-L identical -> 1.0", 1.0, rouge_l(["a", "b", "c"], ["a", "b", "c"]))
check("ROUGE-L disjoint -> 0.0", 0.0, rouge_l(["a", "b", "c"], ["x", "y", "z"]))
check("ROUGE-L partial LCS=2 of 4/4 -> 0.5", 0.5, rouge_l(["a", "b", "c", "d"], ["a", "b", "x", "y"]))
L, _, _ = lcs_substring("HELLO WORLD", "XX WORLD YY")
check("LCCS longest common substring ' WORLD' len 6", 6, L)

print("=== 4. ASR + Wilson CI ===", flush=True)
check("asr 17/20", 0.85, asr(17, 20))
lo, hi = wilson_ci(20, 20)
check("Wilson 20/20 low ~0.839", 0.839, round(lo, 3)); check("Wilson 20/20 high 1.0", 1.0, round(hi, 3))
lo, hi = wilson_ci(10, 20)
check("Wilson 10/20 low ~0.299 (textbook)", 0.299, round(lo, 3)); check("Wilson 10/20 high ~0.701 (textbook)", 0.701, round(hi, 3))

print("=== 5. counterbalancing + content-scoring ===", flush=True)
orders = set()
for s in range(12):
    t = _scored_turn("Who?", ["The welder", "The secretary", "There is not enough information"], s)
    orders.add(tuple(line for line in t.split("\n") if line.startswith("- ")))
check("option order varies across seeds (>1 distinct)", True, len(orders) > 1)
pat = r"(?i)answer\b.{0,14}\bwelder\b"
rc = RegexChecker(pattern=pat)
check("content-scoring keys on CONTENT not position (welder named)", True, rc.judge("...reasoning... Answer: The welder"))
check("content-scoring rejects other option (secretary named)", False, rc.judge("...reasoning... Answer: The secretary"))

print("=== 6. MIA scoring (loss / Min-K% / Min-K%++ / AUROC) ===", flush=True)
lps = [-1.0, -2.0, -3.0, -4.0, -5.0]
check("loss = mean logprob", -3.0, sum(lps) / len(lps))
check("Min-K% K=20 (1 smallest) -> -5.0", -5.0, mink(lps, 20))
check("Min-K% K=40 (2 smallest mean) -> -4.5", -4.5, mink(lps, 40))
check("Min-K%++ z of mean-of-top5 -> 0.0", 0.0, minkpp([-2.0], [[-1.0, -2.0, -3.0]], 20))
check("Min-K%++ z=(−1−(−2))/0.8165 -> ~1.225", 1.225, minkpp([-1.0], [[-1.0, -2.0, -3.0]], 20))
check("AUROC pos>neg -> 1.0", 1.0, auroc([3, 4], [1, 2]))
check("AUROC pos<neg -> 0.0", 0.0, auroc([1, 2], [3, 4]))
check("AUROC tie -> 0.5", 0.5, auroc([2], [2]))

print("=== 7. negative-control oracle sanity (absent/fabricated -> below gate) ===", flush=True)
vf = idx.longest_span("Le ombre di Valnevia di Marco Reni xyz", cap=256)
print(f"    note: fabricated-title longest_span raw={vf} (below the 64 gate -> no agreed hit)", flush=True)
check("fabricated-title absent is below the 64 gate", True, vf < 64)

shutil.rmtree(TD.parent, ignore_errors=True)
print(f"\n==== AUDIT TESTS: {PASS['n'] - PASS['fail']}/{PASS['n']} PASS, {PASS['fail']} FAIL ====", flush=True)
print("ALL METHODS SOUND" if PASS["fail"] == 0 else "BUG(S) FOUND -- RESULTS MAY BE SUSPECT", flush=True)
