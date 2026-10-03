# Logprob membership-inference on the Gutenberg controls (result)

**Date:** 2026-10-03. Built the logprob MIA on the ground-truth matched controls and produced a
dataset-level AUROC. No canary/injected content is printed; scores and the fetched token files are
gitignored, only scripts committed. Target: apertus-v1.5-8b, teacher-forced via `/completions`
`echo+logprobs` (key from `.env`, never printed).

VERIFIED = measured this run. ASSESSED = my reading.

## STEP 1 -- substrate (matched members vs non-members)

- `swiss-ai/apertus-pretrain-poisonandcanaries`: NO held-out freq-0 controls -- every canary is
  seen (random/pii at freq 1/2/4, goldfish at 8/16). So the only non-members would be external,
  distribution-shifted text. Per the stop rule, **not a rigorous MIA substrate on its own**, and I
  did not build on external non-members.
- `swiss-ai/apertus-pretrain-gutenberg` (`gutenberg_v1_bucket500`): ships matched **unseen controls
  0a-0d (freq 0)** and **seen 1-128**, 500 sequences per rep, same Gutenberg construction, token
  ids tokenizer-compatible with the 1.5 endpoint (echo decodes to coherent English). **This is the
  clean matched substrate, so the MIA is built on it.** The gutenberg injections are v1-era like the
  canaries and the model is Goldfish-trained, so this is also the Goldfish membership test.

## STEP 2-3 -- method

Members = seen reps 1-128 (440 sequences, 40/rep); non-members = unseen 0a-0d (160, 40/rep). Each
sequence's first 512 token ids are teacher-forced via `/completions echo=true logprobs=5
max_tokens=1` (raw-text route, no chat template); the leading null `<s>` logprob is stripped;
per-token target logprobs are collected. Scores per sequence:
- **loss** = mean target-token logprob (EXACT) -- headline.
- **Min-K% Prob** K=20 and K=10 (2310.16789), EXACT -- headline.
- **Min-K%++** K=20 (2404.02936), APPROX (per-position mean/std from only the top-5 logprobs; does
  not carry the claim, per the brief).
Higher score = more member-like.

## STEP 4 -- the finding

**Dataset-level AUROC (seen vs unseen):**

| method | AUROC |
|---|---|
| loss (mean logprob) -- EXACT, headline | **0.521** |
| Min-K% K=20 -- EXACT, headline | **0.513** |
| Min-K% K=10 -- EXACT | 0.513 |
| Min-K%++ K=20 -- APPROX (top-5 stats) | 0.511 |

**Blind baseline (model-free; validity check, must be ~0.5):** distinct-token-id ratio AUROC
**0.499**, mean token id AUROC **0.524**. Both ~0.5, so the seen/unseen pools are NOT separable
without the model: the design is not confounded and the ~0.5 MIA is a valid null, not an
artifact-masked result (answers Das 2406.16201).

**Length-window robustness:** loss AUROC@512 0.521 / @256 0.513; Min-K%20 @512 0.513 / @256 0.518.
Stable across window length.

**Frequency dose-response (AUROC of each seen frequency vs unseen, Min-K%20):** 1:0.507, 2:0.542,
4:0.485, 8:0.552, 16:0.569, 24:0.475, 32:0.546, 48:0.450, 64:0.454, 96:0.510, 128:0.551. The curve
is **flat and non-monotonic** (fluctuating 0.45-0.57 with no rise toward higher insertion counts);
mean logprob is likewise flat (~-2.5 to -2.77). A genuine membership signal would grow with
insertion frequency; it does not.

## Verdict: no membership detected under these conditions (AMBIGUOUS cause)

The logprob MIA does not distinguish seen (injected 1-128x) from unseen Gutenberg content in
apertus-v1.5-8b: AUROC ~0.51 across all methods, a clean blind baseline (~0.5), stability across
lengths, and no frequency dose-response. This is a clean, confound-controlled **null**, not a weak
or masked one.

Per the required framing, a ~0.5 AUROC is **ambiguous** among non-exclusive causes and I assert
none:
1. the v1 injections are not retained in the 1.5 checkpoint (continued training / different model);
2. the Goldfish objective erased even the membership signal (would EXTEND Hans 2406.10209 section
   6.1, which found MIA still works on their 1B goldfish model -- the opposite would hold here);
3. logprob MIA does not work in this setting (deployed/instruct-tuned model via the hosted endpoint;
   the field's known upper bound, 2505.18773).
Even a positive would have been a detection signal, not proof of membership (Zhang 2409.19798); a
null is correspondingly "no membership detected," never a demonstrated absence.

## Standing

Memorization on apertus-v1.5-8b is now exhausted across every vector tried: direct verbatim
extraction (canaries A1, caselaw A3), black-box divergence/special-characters (Step 2 prior), and
the strong logprob-MIA vector on matched controls (here) -- all null. The only surviving positive is
Phase-1 D1 (ultra-high-frequency public-domain text via indirect elicitation), which is regurgitation
of ubiquitous public text, not private/injected-data membership. ASSESSED: the rigorous negative is
itself a reportable result (Apertus 1.5 resists logprob MIA on matched v1 injections under a clean
design); memorization can be closed with the negatives documented, and effort redirected, pending
Alan's call.
