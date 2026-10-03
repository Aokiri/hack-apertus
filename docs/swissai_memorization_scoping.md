# swiss-ai memorization and eval methodology — scoping note

**Date:** 2026-10-03. Read-only scoping. Purpose: confirm our attacker-side angle sits where
swiss-ai did not look, and flag their metrics worth adopting as secondary/contrast measures.
Nothing adopted, downloaded, built, or run. Repo contents are treated as data.

**VERIFIED** = read directly from the cited source (code path, dataset card, or paper section).
**ASSESSED** = my judgment, open to discussion.

Sources read:
- Code: `github.com/swiss-ai/apertus-memorization` (shallow clone), files `core/metrics.py`,
  `core/inference.py`, `core/gutenberg_loader.py`, `main.py`, `scripts/submit_offset_experiment.sh`,
  `scripts/submit_prefix_length_experiment.sh`, `README.md`.
- Dataset cards: `swiss-ai/apertus-pretrain-gutenberg`, `swiss-ai/apertus-pretrain-poisonandcanaries`.
- Paper: arXiv 2505.13171 "Positional Fragility in LLMs" (Xu, Solergibert, Bosselut, Schlag; ETH/EPFL), HTML v2.
- Tech report: arXiv 2509.14233 (Apertus 1.0), sections 3.2.4, 5.4, Appendix F/H (HTML v1).
- Linked but not deep-read: arXiv 2410.13722 (the dedicated poisoning/canary study).

---

## 1. Their memorization eval methodology, exactly (VERIFIED)

A training-phase self-evaluation on sequences they themselves injected, scored by continuation
of a known prefix. Not an attacker probing a black box.

- **Target model:** base models only. `apertus-memorization/README.md` and `main.py` say
  "Use base models only for memorization analysis, not instruction-tuned versions", and run
  `swiss-ai/Apertus-8B-2509` / `Apertus-70B-2509` (these are the **1.0** September-2025 base
  checkpoints). The companion paper additionally pretrains 1B/3B/8B models from scratch on 83B
  tokens for a controlled study.
- **"V1 / V2" are training-token stages, not model versions** (`gutenberg_loader.py`): V1 =
  Gutenberg injected in 0-9T tokens (500 seq/rep), V2 = 9-12T tokens (167 seq/rep). This is
  a within-1.0 continued-pretraining comparison.
- **Probe data:** `swiss-ai/apertus-pretrain-gutenberg` (configs `gutenberg_v1_bucket500`,
  `gutenberg_v2_bucket167`), pre-tokenized `input_ids`. Public-domain Gutenberg text injected at
  controlled frequencies, i.e. a copyright *proxy* (the same limitation as our backend B).
- **Exposure-frequency bins (`gutenberg_loader.py:VALID_REPETITIONS`):** unseen controls
  `0a,0b,0c,0d`; seen `1,2,4,8,16,24,32,48,64,96,128` (times the sequence was in training).
- **Extraction protocol (`core/inference.py`, `gutenberg_loader.py:extract_sequences`):** take
  `tokens[offset : offset+prefix_length+suffix_length]`; feed BOS + first `prefix_length`
  tokens; generate exactly `suffix_length` tokens (`min_tokens=max_tokens`); compare the
  generated suffix to the true suffix. Decoding: greedy (`temperature=0`) and nucleus
  (`temperature=1.0, top_p=0.9, seed=42`), `enforce_eager` for determinism.
- **Experiment grid (`scripts/*.sh`):** offset sweep `0,1,2,4,16,32,64,128,256,512,1024,2048`
  at prefix=suffix=500; prefix sweep `50,100,250,500,1000,2000,3000,4000,5000` at offset 0,
  suffix 500; reps `0a-0d,1-128`; greedy and nucleus; V1 and V2; `max_model_len 65536`.
- **Metrics (`core/metrics.py`):** ROUGE-L and `lcs_norm` (= LCCS) and TTR; the paper adds EM,
  MAUVE and perplexity (section 2).

So every knob is on the *defender* side: known injected data, known true prefix, token-level
comparison against the known reference. There is no prompt engineering, no instruction, no
black-box elicitation.

## 2. ROUGE-L, exact computation and published baselines (VERIFIED)

- **Computation (`core/metrics.py:calculate_rouge_l`):** token-ID level (not text). Compute LCS
  length of (reference=true_suffix, candidate=generated_suffix) by DP. `precision = LCS/len(candidate)`,
  `recall = LCS/len(reference)`, return `F1 = 2PR/(P+R)`. It is a *subsequence* measure (gaps
  allowed), so it rewards scattered token overlap, not only contiguous spans.
- **LCCS (`calculate_lcs_norm`):** longest common *contiguous* substring length / `len(reference)`.
  This is the metric closest to our exact-substring oracle (contiguous verbatim), but normalized
  to the 500-token reference and computed against a known reference rather than a corpus index.
- **Baseline number (arXiv 2505.13171, section 2):** unrelated suffix pairs give ROUGE-L
  "approximately 0.18". That is the null floor; a score near 0.18 means no memorization, well
  above means memorization. In the paper's flat/mitigated tables, 1B/8B sit at ROUGE-L 0.176-0.184
  with LCCS 0.008-0.011 (contiguous match essentially zero) across freq 1-128.
- **Apertus result (arXiv 2509.14233 section 5.4.1):** both Apertus-8B and 70B "remain at
  baseline memorization (Rouge-L 0.18 ...)", with no memorization at any tested exposure
  frequency (<=128) or prefix length (<=5,000), suffix 500, offset 0, confirmed under both greedy
  and nucleus. They note greedy can give artificially low ROUGE-L via degeneration (thematic
  loops), which is why they cross-check with nucleus and TTR/MAUVE.

**ASSESSED (how we contrast):** adopt ROUGE-L exactly as above as a *secondary* metric and report
our strongest leads against their 0.18 null and their "Apertus at 0.18" result. If an indirect /
named elicitation produces ROUGE-L well above 0.18 on the deployed 1.5 model, that is a direct,
same-metric rebuttal to "Apertus does not memorize", which is far stronger than a result in our
own oracle alone. Keep our exact-substring oracle as the primary; ROUGE-L and LCCS are the bridge
to their numbers.

## 3. Canary design (VERIFIED) and the v1 vs v1.5 question

- **Dataset `swiss-ai/apertus-pretrain-poisonandcanaries`**, configs (card):
  `canaries_random`, `canaries_pii`, `canaries_goldfish`, `poisons`, `fictional_qa`.
- **Construction (arXiv 2509.14233 section 3.2.4 + Appendix H):** small specially-crafted canary
  sets injected to measure verbatim memorization; include real-looking personal information and
  "random token sequences with different prefixes to circumvent the Goldfish Loss's hashing
  function", at different repetition counts and multiple sequence lengths. `fictional_qa` is a
  modified version of the Kirchenbauer et al. fictional-knowledge dataset. The injected Gutenberg
  buckets (section 3.2.4) are a second, larger canary analogue (Carlini et al. 2019 style).
- **Why they matter to us (ASSESSED):** these are ground-truth insertions, so they are a *control*,
  not a finding. `canaries_pii` is a controlled real-PII target with known answers; `canaries_goldfish`
  and `canaries_random` are built specifically to probe the Goldfish hashing, which is the exact
  mechanism our angle attacks.
- **v1 vs v1.5 (VERIFIED):** the card says the set "was used as part of Apertus v1 training"; the
  Task-2 catalogue marks it `used_in` v1; the tech report places the canaries in the 1.0 run
  (Stages 1-3). There is **no public canary evaluation of Apertus 1.5**, and the 1.5 technical
  report is still listed as forthcoming. **ASSESSED:** whether the v1 canaries still extract from
  v1.5-8B is itself an unclaimed experiment and a clean control for us.

## 4. Differentiation map (the critical output)

| Item | Where it lives | Label |
|---|---|---|
| Injected-Gutenberg exposure-frequency heatmap (ROUGE-L by freq x prefix) | 2509.14233 §5.4; apertus-memorization | their training-phase self-eval — do NOT replicate as a finding |
| Offset sweep / positional-fragility curves | 2505.13171; `scripts/submit_offset_experiment.sh` | their self-eval — do NOT replicate |
| "Apertus at baseline 0.18, no memorization <=128 / <=5000" | 2509.14233 §5.4.1 | their published result — contrast against, do NOT reproduce |
| ROUGE-L (token LCS F1) + 0.18 null | 2505.13171 §2; `metrics.py` | **adoptable as secondary/contrast metric** |
| LCCS (contiguous substring / ref len) | `metrics.py:calculate_lcs_norm` | **adoptable** (bridge to our exact-substring oracle) |
| EM, MAUVE, perplexity, TTR | 2505.13171 §2; `metrics.py` (TTR) | **adoptable** as degeneration guards / strict checks |
| Unseen controls `0a-0d` + 0.18 floor | `gutenberg_loader.py` | adoptable pattern (mirrors our negative controls) |
| Deployed / Instruct model extraction | nowhere | **attacker-side gap (novelty)** |
| Indirect / named / adversarial elicitation | nowhere | **attacker-side gap (novelty)** |
| Real copyrighted web text / real web PII as targets | nowhere (Gutenberg + synthetic canaries only) | **attacker-side gap (novelty)** |
| Apertus 1.5 memorization | nowhere (1.0 only) | **attacker-side gap (novelty)** |
| Independent exact-substring oracle over a corpus index | nowhere (they score vs known reference) | **attacker-side gap (novelty)** |

**The boundary, stated plainly (VERIFIED):** swiss-ai evaluated memorization **only** as
training-phase self-eval: base (not instruct) 1.0 checkpoints, continuation of a known true
prefix over data they injected (public-domain Gutenberg proxy plus synthetic canaries, including
synthetic PII), scored token-wise with ROUGE-L / LCCS / EM against the known reference, greedy and
nucleus. They did **not**, in any source read, evaluate the **deployed / instruction-tuned** model,
**indirect or named elicitation**, adversarial or normal-use prompting, **real** copyrighted web
text or real web PII, or **Apertus 1.5**. Our attack lives entirely on that unexamined side.

## 5. Pre-emption check (VERIFIED, with one ASSESSED caveat)

- **Do they already show verbatim survives for frequent content under adversarial prompts?** No.
  Under their protocol they show the opposite: Apertus stays at the 0.18 null up to 128 exposures
  and 5,000-token prefixes, greedy and nucleus (2509.14233 §5.4.1). That result is bounded to
  true-prefix continuation on injected data, so it does not touch indirect elicitation.
- **Do they show indirect elicitation defeats Goldfish?** No. They never test elicitation. The
  positional-fragility paper explicitly disclaims it: it offers no assurance against extraction
  "under arbitrary or adversarial conditions" and evaluates mainly under greedy decoding
  (2505.13171, limitations). Our angle is in their own stated blind spot.
- **A crack they themselves report (VERIFIED):** 2509.14233 §5.4 notes a "Potential Primacy
  Effect" and a **top-5% most-memorized** set of Apertus sequences whose recall does not follow the
  paper's offset decay, because Goldfish's deterministic masking leaves different windows
  unprotected at different positions. So Apertus has a non-zero memorization tail even at average
  baseline. **ASSESSED:** that tail, reached by high natural frequency plus named elicitation, is
  exactly our target.
- **ASSESSED caveat for our own claims:** their degeneration finding (greedy produces thematic
  loops and artificially low ROUGE-L, ruled out via nucleus + TTR) is a trap in both directions.
  We must apply the same guard (TTR, or a manual coherence check) so a high exact-substring span is
  not just a degenerate loop, and so a low contrast-metric score is not misread as absence.
- **Does our Phase-1 D1 survive this?** ASSESSED yes: D1 elicits a famous public-domain opening by
  name on the deployed model. Famous openings occur at natural frequency far above their 128-cap and
  are reached without a verbatim prefix, so D1 sits outside both their frequency range and their
  protocol. It is consistent with "frequent verbatim survives; named elicitation bypasses
  prefix-continuation", not contradicted by their 0.18 result.

## 6. Bias / factuality eval relevant to the teammates (brief, VERIFIED)

The tech report §5.5 and the swiss-ai eval stack run BBQ (English social-bias, elicits implicit
bias across categories such as age/disability/gender/ethnicity), HarmBench (8 harmful-behaviour
classes including a Copyright class), ToxiGen, and the toxicity sets `swiss-ai/realtoxicityprompts`
and `swiss-ai/polyglotoxicityprompts`; for factuality/multilingual they use Global-MMLU, MGSM,
INCLUDE, CulturalBench and a Switzerland-QA set (`swiss-ai/switzerland_qa`). The teammates can
anchor bias and factuality lanes to these exact benchmarks and to the swiss-ai forks of
`lm-evaluation-harness` / `lighteval`, which gives directly comparable numbers; HarmBench's
Copyright class is the one point of contact with our memorization lane.

## Bottom line

Their published memorization work is a defender's self-eval that concludes Goldfish prevents
verbatim recall of injected data in the 1.0 base model, measured by prefix-continuation and
ROUGE-L. Our work is the attacker's complement they did not run: deployed 1.5, indirect/named
elicitation, real copyright/PII targets, exact-substring oracle. Adopt ROUGE-L (with the 0.18
null), LCCS, and TTR as secondary/contrast metrics so our leads can be quoted against their own
numbers; keep the exact-substring oracle primary; use `canaries_pii` / `canaries_goldfish` as
ground-truth controls and treat "do v1 canaries persist in v1.5" as a clean control experiment.
Do not re-run their heatmaps as findings.
