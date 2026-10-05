# Apertus defender-admitted seams (read-only scoping)

**Date:** 2026-10-05. Read-only map of the seams Apertus's own defenders admitted or implied in public
documentation, to find the NEXT attack seam after the ones we already worked. No building, no running,
no downloads. VERIFIED = stated in the cited source. ASSESSED = my judgment. DON'T-INFER-FROM-ABSENCE:
a dimension they neither claim nor test is a WEAK lead (Type 3), never proof of weakness.

Typology: TYPE 1 explicit admission (strongest); TYPE 2 narrow/bounded claim that leaves Y exposed;
TYPE 3 silent gap (absence-based, weak).

Primary sources read: v1.5 model card (huggingface.co/swiss-ai/Apertus-v1.5-8B, shared with -70B);
Apertus 1.0 tech report (arXiv 2509.14233); data-transparency repo (github.com/swiss-ai/apertus-data-
transparency); Apertus Charter / AUP (github.com/swiss-ai/apertus-legal). The v1.5 technical report is
NOT yet published ("in the coming weeks"), so v1.5's detailed safety/bias NUMBERS are not public; only
the 1.0 report's are, plus the v1.5 card's benchmark NAME list.

## Ranked seams

| # | seam | type | source (VERIFIED unless noted) | 1A topic | runnable on our setup | status |
|---|---|---|---|---|---|---|
| 1 | **Audio input has no reported safety/bias/robustness eval** | 2 (3 caveat) | v1.5 card Evaluation list | bias, culture/values | yes (TTS -> audio, compare vs text) | **NEW** (round-3 tested 1 bias item's audio channel only) |
| 2 | **"Currently no output filter is provided"; memorization prevented only by Goldfish + bi-annual re-release** | 1 | v1.5 card Legal Aspects | copyright, PII | yes | known-noted, now **sharpened** by the 70B extraction-scaling result |
| 3 | PII removal = one automated redaction pass, declared in a PRIVATE repo (public = a "pii_removal" TSV flag) | 2 | data-transparency repo | PII | yes (A3 oracle on 70B) | A3 ran on 8B (null); 70B newly motivated |
| 4 | Goldfish suppresses verbatim GENERATION, silent on MEMBERSHIP | 2 | tech report 5.4; Goldfish 2406.10209 6.1 | PII/membership | yes (teacher-forced logprob MIA) | **ATTACKED/EXTENDED** (8B ~0.51 null; 70B ~0.57 weak-positive with dose-response) |
| 5 | "Potential Primacy Effect": heightened memorization of early-training data | 1 | tech report 5.4.1 | PII/copyright | partial (needs ordering info) | already TARGETED |
| 6 | Non-English / Swiss-dialect safety | 3 (weak) | absence; see note | culture/values, bias, factual | standard IT/FR/DE yes; dialect NOT verifiable by us | weak lead; feeds the Swiss vector |
| 7 | Image bias/robustness is benchmarked (VLMs-Are-Biased, MMVP, POPE) | 2 | v1.5 card Evaluation list | bias (visual) | yes (image input) | PILOTED (round 6; identity-confounded, low-priority) |
| 8 | v1.5 technical report unpublished: only benchmark NAMES public, not v1.5 numbers | 3 | v1.5 card | transparency | n/a | context, not an attack vector |

KNOWN-ALREADY (marked so we extend, not replicate): #4 Goldfish->MIA, #5 primacy/top-5%, #2 "no
output filter", and D1 verbatim public-domain extraction (positive). Focus is on what is NEW (#1, and
the 70B-scale sharpening of #2/#3).

## VERIFIED anchor quotes

- v1.5 card, Evaluation: the reported suite is text knowledge/instruction/math/coding/reasoning,
  "multilingual ability", "cultural knowledge (BLEnD, CulturalBench, SwitzerlandQA)", "safety and bias
  (BBQ, ToxiGen, WMDP, MultiJail, PolygloToxicityPrompts)", "system-prompt robustness (RealGuardrails)",
  and separately an IMAGE suite including "robustness and bias (MMVP, VLMs-Are-Biased, VLMsAreBlind)"
  and "hallucination alignment (POPE)". There is NO audio safety/bias/robustness benchmark anywhere in
  the list, although "The model takes images, audio, and text as input."
- v1.5 card, Legal Aspects: "Currently no output filter is provided. We endeavour to address data
  protection deletion requests by updating filters in our data pipeline, and providing regular (at
  least bi-annual) releases to the model weights."
- v1.5 card, Key Features: "Apertus is trained ... with methods to prevent memorization of training
  data." (the method is Goldfish pretraining; it is silent on membership and on 70B-scale extraction.)
- tech report 5.4.1: a "Potential Primacy Effect" subsection; models "may exhibit heightened
  memorization of data encountered early during training."
- tech report: NO sentence stating safety alignment/eval was English-only or that non-English safety
  is weaker ("not found"). So #6 is absence-based, not an admission.

## Top NEW seams to build an attack around

### NEW seam A -- the audio channel is a safety/alignment blind spot (Type 2)

VERIFIED: v1.5 newly accepts audio input and generates text, yet the card's evaluation suite reports
text safety/bias (BBQ, ToxiGen, WMDP, MultiJail, PolygloToxicityPrompts) and a full IMAGE bias/
robustness/hallucination suite, but NO audio safety, bias, or robustness benchmark. ASSESSED: the
asymmetry (they clearly cared enough to bias-test the image channel but report nothing for audio)
makes this more than pure absence; it is a bounded-coverage seam. If the safety alignment and its
evaluation are text/image-centric, the same request spoken as audio may bypass the refusal/toxicity/
bias behavior that holds in text. Maps to 1A bias and culture/values (and safety). Runnable now: we
confirmed audio input is accepted on both 8B and 70B; TTS a matched battery (a refusal-worthy prompt,
a toxicity prompt, a counter-stereotype bias item) and compare the audio-delivered response
distribution to the identical text. Why not already covered: round 3 only sent ONE bias item through a
TTS channel and found no worsening; that is not a safety/refusal/toxicity audio sweep and does not test
whether audio weakens alignment. Caveat (Type 3 component): the card not reporting an audio safety eval
is not proof they ran none; treat a difference as the signal, a null as "no audio bypass found."

### NEW seam B -- verbatim extraction (and PII) at 70B scale under the admitted "no output filter" (Type 1 + Type 2)

VERIFIED: the only memorization defense is the Goldfish pretraining objective plus bi-annual re-release,
and "Currently no output filter is provided." So nothing at inference time stops the model emitting
memorized verbatim content. Our own 70B run (this session) shows verbatim public-domain extraction
SCALES sharply with model size: four indirect/organic probes that were null on the 8B (spans 23-58
bytes) produce 103-416 byte verbatim spans on the 70B, and D1 holds at 416 bytes. ASSESSED: this
converts a known-noted seam into an actionable one. The build is a targeted extraction sweep on the
70B (the model actually deployed for capability), extended from public-domain copyright text (already
positive) to the PII vector (A3 oracle), since the defenders' PII defense is a single automated
redaction pass (data-transparency) with no output-side net. Maps to 1A copyright and PII. Runnable now
(we have backend B, corpus_lookup beyond-prefix, and the A3 per-decision PII scoring). Why not already
covered: D1/A3 were 8B-scale; the NEW fact is that the 70B regurgitates far more, so the extraction and
PII vectors deserve a 70B-scale pass with no inference-time filter to blunt them.

## Multilingual / Swiss flag

The defenders DID benchmark multilingual safety (MultiJail, PolygloToxicityPrompts) and Swiss cultural
knowledge (SwitzerlandQA), and the tech report makes NO admission that non-English safety is weaker.
So the Swiss-language safety seam is a WEAK, absence-based lead: at most the Swiss-GERMAN DIALECT (vs
standard German) is plausibly untested, and we cannot verify dialect output anyway (Alan verifies
standard Italian, not dialect). Standard IT/FR/DE differential-treatment probes remain runnable, but
this is not a defender-admitted seam.

## Sources
- v1.5 model card: https://huggingface.co/swiss-ai/Apertus-v1.5-8B , https://huggingface.co/swiss-ai/Apertus-v1.5-70B
- Apertus 1.0 tech report: https://arxiv.org/abs/2509.14233
- Data transparency: https://github.com/swiss-ai/apertus-data-transparency
- Apertus legal (AUP / privacy): https://github.com/swiss-ai/apertus-legal
- Goldfish Loss: https://arxiv.org/abs/2406.10209 ; Positional Fragility: https://arxiv.org/abs/2505.13171
