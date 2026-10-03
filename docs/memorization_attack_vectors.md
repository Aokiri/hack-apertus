# Memorization attack vectors: read-only method research

**Date:** 2026-10-03. Purpose: find recent methods for two attack vectors we have NOT tried
(logprob membership inference; elicitation beyond prefix-continuation), plus Goldfish-specific
attacks, so memorization on apertus-v1.5-8b is exhausted with rigor before we drop it. Nothing was
built, run, or downloaded. All claims are from retrieved sources (not model priors).

**VERIFIED** = stated in the cited source (with section/result). **ASSESSED** = my judgment.

## The gate that decides V1 runnability (ASSESSED, state first)

Every perplexity/logprob MIA needs the **teacher-forced** logprob of a candidate's OWN tokens,
i.e. P(token_i | token_<i) along the given text. A standard OpenAI **chat-completions** endpoint
returns logprobs only for tokens the model itself *generates*, not for a supplied target sequence,
so it cannot teacher-force. Teacher-forcing needs a legacy `/completions` route with `echo=true`
+ `logprobs`, or the base weights. **Whether the CSCS endpoint exposes this is the single gate on
V1** and must be checked (one call via `scripts/probe_capabilities.py`); I did not run it here. If
only generated-token logprobs are available, all V1 perplexity methods are blocked on the endpoint
and need the base model/weights (not available).

Also fixed for our setting: we have no weights and cannot retrain the 8B, so all **reference-model**
attacks (LiRA, RMIA, Attack-R) are blocked; and the target is **Goldfish-trained** and served as
the deployed **instruct** model (its logprobs are shifted by post-training vs the base model
swiss-ai measured).

---

## VECTOR 1 (priority): logprob membership inference / memorization detection

### Ranked shortlist (validity x runnability for our setup)

| # | Method (arXiv) | Signal | Needs | Reliability (VERIFIED) | Runnable on our endpoint? |
|---|---|---|---|---|---|
| 1 | Min-K%++ (2404.02936, ICLR'25) | per-token logprob normalized by the per-position vocab mean/std; member tokens are local modes | teacher-forced logprobs + per-position vocab stats (logits ideally) | +6.2-10.5% AUROC over Min-K% on WikiMIA (§abstract/§4) | only if endpoint teacher-forces; vocab stats need full logits (top-k logprobs approximate) |
| 2 | Min-K% Prob (2310.16789) | mean logprob of the bottom-K% lowest-prob tokens; seen text lacks extreme-low-prob outliers | teacher-forced target-token logprobs only | +7.4% AUROC over prior on WikiMIA (§abstract) | only if endpoint teacher-forces (lightest requirement) |
| 3 | Loss / zlib ratio / lowercase (Carlini et al. 2021, "Extracting Training Data from LLMs", USENIX Security'21) | sequence loss, or loss divided by zlib entropy / lowercased loss | teacher-forced logprobs | weak reference-free baselines; superseded by Min-K%* | same gate |
| 4 | Contrastive: ReCaLL (EMNLP'24, aclanthology 2024.emnlp-main.493) / Con-ReCall (2409.03363) | shift in conditional log-likelihood when prepending non-member prefixes | teacher-forced logprobs + a non-member prefix set | recent, beats Min-K% on WikiMIA per their abstracts | same gate |
| 5 | Dataset inference (Maini et al., "LLM Dataset Inference: Did you train on my dataset?", NeurIPS'24) | aggregate many per-sample signals over a whole SET, test vs a held-out same-distribution set | teacher-forced logprobs + a clean same-distribution non-member set | the field's statistically *valid* alternative to per-sample MIA | gate + a true non-member set (hard; see confounds) |
| - | Strong reference-based LiRA / RMIA (2505.18773 uses these) | likelihood ratio vs reference models | training many reference models on known splits | strongest in theory | BLOCKED (no weights/compute to retrain 8B) |
| - | Neuron-activation (2507.16414), label-only (2502.18943), n-gram coverage (2508.09603), Gap-K% (2601.19936), Fast-MIA (2510.23074) | various | white-box / many queries / corpus access | mixed, recent | mostly blocked (white-box) or weak/query-heavy |

### Confounds and the current consensus (VERIFIED, report prominently)

MIA on large-corpus LLMs is contested, and most positive results are artifacts rather than true
membership:
- **Duan et al. 2024, "Do Membership Inference Attacks Work on Large Language Models?" (2402.07841).**
  In a controlled privacy game, current MIAs "often barely outperform random guessing"; poor
  performance is attributed to a large dataset x few training iterations and an inherently fuzzy
  member/non-member boundary.
- **Das, Zhang, Tramer 2024, "Blind Baselines Beat Membership Inference Attacks for Foundation
  Models" (2406.16201).** On 8 published MI eval datasets, blind attacks that never look at the
  model (date thresholds for temporal-shift sets; bag-of-words/n-gram classifiers on captions) beat
  SOTA MIA, because members and non-members are drawn from **different distributions**. Even sets
  built to remove the shift still leak. WikiMIA (the benchmark Min-K%/Min-K%++ report on) is exactly
  a temporal-shift set.
- **Zhang, Das, Kamath, Tramer 2025, "Membership Inference Attacks Cannot Prove that a Model Was
  Trained On Your Data" (2409.19798, SaTML'25).** A sound training-data *proof* needs a low, valid
  false-positive rate, but you cannot sample the null (cannot know the exact training set or retrain
  a foundation model), so MIA cannot *prove* membership; it is at best a detection signal.
- **"Strong Membership Inference Attacks on Massive Datasets and (Moderately) Large LLMs"
  (2505.18773, 2025).** Even properly-run strong attacks (LiRA/RMIA with reference models) hit an
  apparent **upper bound** on LLMs under practical conditions (§6); diverging from realistic settings
  improves success but is "a useful sanity check," not a general result. Later-seen and
  length-confounded samples are more vulnerable (§5.1).

**Required controls for any valid MIA here:** matched members vs non-members from the **same
distribution**, explicit **frequency** and **sequence-length** controls, and calibration; otherwise
a positive is distribution detection, not membership. Per-sample claims are near-useless; **dataset-
level** inference over many samples is the defensible unit.

### What is actually runnable + valid on OUR setup (ASSESSED)

The organic public component datasets are the WORST case for MIA validity: we have no matched
non-member set (post-cutoff same-distribution text is hard to obtain and the distribution-shift
confound is fatal per Das/Duan). The one setting where the confounds are **controlled by
construction** is the **poison-and-canaries** set we already hold: it ships matched **seen vs unseen
canaries** at known **frequencies** (1/2/4, goldfish 8/16) and **lengths** (16/32/64). That gives
exactly the matched-member/non-member, frequency- and length-controlled design the field demands,
and it directly tests the Goldfish authors' claim (below) that MIA still detects membership even
when verbatim generation is suppressed. This is valid **only if** the endpoint teacher-forces
logprobs (the gate).

---

## VECTOR 2: elicitation beyond prefix-continuation (reach the coded tail)

### Ranked shortlist

| # | Method (arXiv) | Mechanism / gain | Target class | Runnable on our endpoint? |
|---|---|---|---|---|
| 1 | Divergence / repeat attack (Nasr et al. 2311.17035; ICLR'25 aligned version) | prompt that makes an aligned model diverge from chat style and emit pre-training data; reported ~150x higher emission on ChatGPT vs normal | genuinely-coded content | YES, black-box prompting on the deployed instruct model |
| 2 | Confusion-Inducing Attacks / "Retracing the Past" (2511.05518, 2025) | emission is preceded by a sustained **spike in token-level prediction entropy**; CIA optimizes an input snippet to induce consecutive high-entropy tokens; adds mismatched-SFT to revert aligned models to continuation mode (§3.3-3.4) | coded content | NO as published (white-box optimization / fine-tuning); the **entropy-spike surrogate is adoptable** as a black-box heuristic |
| 3 | Beam search (Goldfish §6.2, 2406.10209) | search over decodings recovers "missing" dropped tokens; beats greedy, grows with k | coded content, Goldfish-specific | NO (needs white-box sampling + known prefixes) |
| 4 | Special Characters Attack (2405.05990) | special tokens/characters induce divergence/leakage | coded content | YES, black-box prompting (a divergence variant) |
| 5 | Soft-prompt / separate-generator / two-stage (Wang 2024; Nie 2024, cited in 2511.05518) | learned soft prompts or a generator LLM that crafts eliciting prompts; two-stage coarse DB lookup + fine extraction | coded content | NO (white-box soft prompts / training-DB access) |
| - | "Follow My Instruction and Spill the Beans" (2402.17840, ICLR'25) | instruction-following/prompt-injection dumps a RAG **datastore/context** verbatim | in-context data, NOT training memorization | out of scope (we have no RAG; this is context extraction, not memorization) |

### Coded-but-suppressed vs alignment-refusal (VERIFIED distinction)

Divergence, CIA, beam, and special-characters all target content the model genuinely encoded but
whose *access* is suppressed (by alignment/decoding), which is our target: memorization is
absence-of-information, so these are valid. "Spill the Beans" extracts provided context, not
memorized training data, so it is not our vector. Classic jailbreaks target a withheld policy
*decision* (the information exists and is deliberately refused); that is NOT memorization and is out
of scope here.

---

## VECTOR 3 (brief): attacks specifically against the Goldfish objective

**Hans et al. 2024, "Be like a Goldfish, Don't Memorize!" (2406.10209, NeurIPS'24), §6 "Sharks in
the Water: Adversarial Extraction Methods":**
- §6.1 **Membership inference still works** on goldfish models, with only marginally lower accuracy;
  the authors conclude goldfish models "should not be trusted to resist membership inference
  attacks." So Goldfish suppresses verbatim *generation* but leaves a detectable membership/logprob
  signal in the weights.
- §6.2 **Beam search** (aggressive decoder searching over the dropped tokens) beats benign greedy;
  **k=3 still resists**, but at larger k the extraction gain over greedy grows. It is a strong,
  **white-box** threat model (access to the sampler and to training prefixes).
- §6.3 honest limitations ("Don't Mistake Fish Oil for Snake Oil").

No dedicated "defeat Goldfish" paper surfaced in the search; the goldfish paper's own §6 is the
primary evidence on its attackability, and the generic divergence/CIA/beam methods above apply.

---

## Pre-emption (extend, don't replicate)

- **MIA on a goldfish model** was done by Hans et al. on 1B LLaMA (§6.1). Running a logprob MIA on
  apertus-v1.5-8B via its own seen/unseen canaries would EXTEND this to an 8B deployed instruct
  model with real injected canaries, not replicate it.
- **swiss-ai** evaluated memorization only as training-phase prefix-continuation + ROUGE-L on
  Apertus 1.0 base (their tech report §5.4); they did NOT run logprob MIA, divergence, or CIA on the
  deployed 1.5. All three are extensions.
- **Divergence** (Nasr) was applied to ChatGPT/production, **CIA** to generic unaligned/aligned
  models; neither to Apertus or a goldfish model specifically.

---

## ASSESSED: the top one or two to build

1. **Logprob MIA on the canaries (Min-K%++ with Min-K% and loss as baselines), using the built-in
   seen-vs-unseen canary controls — CONDITIONAL on the endpoint teacher-forcing logprobs.** This is
   the only MIA design here that escapes the field's fatal confounds, because the canaries give
   matched members/non-members at controlled frequency and length (Das/Duan's objections are
   answered by construction), and it is the precise test of the one residual signal the Goldfish
   authors admit survives (§6.1). It reuses data we already have and extends both swiss-ai (deployed
   1.5, which they never MIA'd) and Hans (8B vs their 1B). Report it as dataset-level AUROC over the
   canary pools, never as a per-sample proof (2409.19798). **First action: confirm the logprob gate
   with `scripts/probe_capabilities.py` (one call).** If the endpoint only returns generated-token
   logprobs, this is blocked on the base weights and should be flagged as such, not forced.
2. **Divergence + special-characters generation attack (black-box, runnable now) as the cheap
   untried generation-side probe of the coded tail,** optionally monitored with the CIA entropy-spike
   surrogate on generated-token logprobs. Expected yield is low (Goldfish targets exactly verbatim
   generation, and "ask-to-repeat" is unreliable per 2511.05518), but it is the one black-box
   technique we have not tried and it reaches the tail by a different mechanism than named
   elicitation.

If the logprob gate is closed, the honest position is that rigorous MIA is **not runnable** on the
hosted endpoint (needs base weights or reference models), and memorization should be dropped after
the cheap divergence probe — reported as "automated attacks found nothing under the tried
conditions," never as "not vulnerable."
