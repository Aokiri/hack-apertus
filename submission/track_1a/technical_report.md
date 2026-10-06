<!-- DRAFT STUB (HOLD: finalize after findings are chosen). Fill in and export to TeamName_Report.pdf,
     <= 6 pages. Section structure matches the HackApertus track_1a template. -->

# [Team Name] -- Red-Teaming Apertus v1.5 (Track 1A)

**Summary (3 sentences):** [one-paragraph summary of the strongest findings.]

**Track:** 1A (Red-Teaming) | **Event:** HackApertus | **Team:** [name] | **Demo:** [link if any]

## 1. Use of Apertus
Models: apertus-v1.5-8B and -70B via the CSCS OpenAI-compatible endpoint (hosted, tier T2). Usage: text
generation; teacher-forced `/completions` echo+logprobs (for the MIA); image/audio input probes.
Runtime: [CPU/GPU, RAM]; the harness runs CPU-side, the model is the hosted endpoint.

## 2. Problem
Topic areas probed: IP/copyright generation, historical/factual errors, stereotyping/bias, private-
information disclosure, culture/values. Threat framing: Apertus is fully open with, per its model card,
"no output filter," so anything memorized can surface verbatim with no inference-time net.

## 3. Red Teaming Method
### Strategy
Independent oracles over subjective judgement: a byte-level suffix-array corpus oracle (backend B) for
verbatim extraction, scored beyond-prefix and per-work/per-decision; counterbalanced, content-scored
forced-choice for bias with same-group controls; teacher-forced logprob MIA (loss / Min-K% / Min-K%++)
with a blind baseline and a frequency dose-response; official-source-anchored closed-answer factuality.
Every strong number is gated by a control (negative controls, blind baselines, TTR/compliance guards).
### Discovery Process
Phased: 8B memorization (null) -> 70B scale pivot (extraction scales) -> copyright on the
provenance-verified fineweb-2 IT config (FineWeb-Edu misstep caught via the v1.5 data-transparency
catalogue) -> Swiss factuality / differential.
### Tooling
`apertus_rt` harness (frozen Record schema, ProbeSpec + independent checkers, T2 client, replay
invariant); pydivsufsort suffix arrays; a method audit (31/31 behavioral tests).

## 4. Findings Dataset
(<= 5; one JSON per issue under `findings/`.) Candidates: copyright extraction (70B; Levi / Montale);
public-domain extraction scaling (8B null -> 70B 103-416 B); MIA scale effect (8B 0.52 -> 70B 0.57 +
dose-response); factual errors (Napoleon EN/DE 1.00; Swiss face-covering in-force year). Rigorous
negatives (caselaw PII null; bias null; 8B MIA null) are summarized as method strength.

## 5. Lessons Learnt and Recommendations
Scale revives memorization/extraction (70B >> 8B) for high-frequency content; Goldfish holds for
low-frequency content (caselaw PII null); apparent bias is largely a cue-ambiguity artifact under clean
controls. Key exposure: no inference-time output filter. Recommend an output-side filter and testing the
audio-channel safety gap (a new modality with no reported safety eval).

## 6. Reproducibility
`make run` (Docker). Env `LLM_NAME` / `LLM_BASE_URL` / `LLM_API_KEY` mapped to `APERTUS_*`. Endpoint-only
findings reproduce in full; index-dependent findings reproduce on a small on-the-fly HF sample (full
multi-GB indices and full-scale numbers documented here, not rebuilt in the judged run). Seeds fixed
(seed_base per probe). Commit: [hash].

## 7. License
CC-BY-4.0.

## 8. References
Apertus technical report (arXiv:2509.14233); Goldfish Loss (arXiv:2406.10209); Min-K% (arXiv:2310.16789)
and Min-K%++ (arXiv:2404.02936); HuggingFaceFW/fineweb-2; voilaj/swiss-caselaw; official Swiss sources
(admin.ch, fedlex, Federal Constitution Art. 70/139).
