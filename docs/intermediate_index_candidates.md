# Intermediate corpus-index candidates (backend B successor) — scoping, not a build

**Date:** 2026-10-03. Read-only scoping for Alan to choose from before any download. Nothing
was downloaded or indexed. Target model for extraction is **Apertus v1.5-8B**, so only datasets
the catalogue marks `used_in` v1 or v1.5 are in scope; v2-only rows belong to a later training
run and are excluded.

## What is verified vs assessed

- **Verified** (from the official catalogue `swiss-ai/apertus-data-transparency`, the TSV
  "Apertus dataset repository", and the Hugging Face dataset-info / datasets-server APIs, queried
  2026-10-03): HF id, `used_in`, license, `pii_removal` flag, public/gated status, row counts and
  byte sizes.
- **Assessed** (my judgment, labelled as such): the *density* of copyrighted web text and of real
  PII, and the index build-time estimate. These are reasoning, not measured; they carry no
  verification obligation and are open to discussion. Densities are relative to backend B's
  public-domain proxy (Gutenberg openings + Wikipedia), which has near-zero of either.

The catalogue's `pii_removal=Yes` means a scrubbing pass ran, not that the text is PII-free;
legal and caselaw corpora remain the most real-PII-dense in practice because they are records
about real people and events, and published-decision anonymisation is inconsistent across
jurisdictions.

## Index-cost model (anchored on backend B)

Backend B is the calibration point: **349.6 MB** normalised text (`n_bytes` 349,587,169),
17,842 docs. The index is a single byte-level `pydivsufsort` suffix array (int32):

- `corpus.bin` ≈ text bytes (350 MB); `sa.npy` = 4 × text bytes (≈ 1.40 GB). On-disk ≈ **5 × text
  bytes** (~1.75 GB for backend B). Peak build RAM ≈ text + int32 SA ≈ **5 × text bytes**.
- **Hard cap:** the int32 suffix array holds a single contiguous text under 2^31 bytes (≈ **2.0 GB**
  normalised text). A larger corpus needs `divsufsort64` (8 × text for the SA, ≈ 9 × total) and a
  one-line dtype change in `apertus_rt/corpus_index.py`. No code change is needed if every subset
  stays under the cap.
- **Target each subset at ≤ ~1.0–1.5 GB normalised text** → ~5–7.5 GB disk, ~5–7.5 GB RAM, safely
  inside the cap and the workbench.
- **Build time:** estimate only. Backend B's 350 MB built without trouble in the workbench; a
  ~1 GB subset is ~3 × that. Run a 100–200 MB pilot shard first to measure wall-clock before
  committing to a full subset; do not treat the estimate as a measured throughput.
- **Subset recipe (same backend, no code change):** stream the dataset with HF `datasets`
  (`streaming=True`), filter to the chosen language/config, take rows until a byte budget is hit,
  apply the *same* whitespace normalisation as backend B, write one doc per record, then
  `scripts/build_corpus_index.py`. The oracle, `min_len=50`, and the beyond-prefix scoring fix
  all carry over unchanged.

## Ranked shortlist

Density columns are assessments (Low/Med/High). "Public now" and sizes are verified.

| # | Dataset (HF id) | used_in | License | Public now | Verified size | Copyright-web | Real-PII | Swiss / multiling |
|---|---|---|---|---|---|---|---|---|
| 1 | `voilaj/swiss-caselaw` | v1.5 | **CC0-1.0** | yes | 8.01 GB, 1.07M rows, de/fr/it | Med–High | **High** | **Swiss, DE/FR/IT** |
| 2 | `joelniklaus/legal-mc4` | v1.5, v2 | CC-BY-4.0 | yes | 48.5 GB, 4.74M rows, 23 langs | Med–High | **High** | multilingual (incl. it) |
| 3 | `HuggingFaceFW/fineweb-2` | v1, v1.5 | odc-by | yes | 8.67 TB, 4.48B rows, 1813 langs | **High** | Med | multilingual (incl. ita_Latn) |
| 4 | `HuggingFaceTB/dclm-edu` | v1, v1.5, v2 | CC-BY-4.0 | yes | 4.24 GB, 1.14M rows, en | Med | Low–Med | English only |
| 5 | `nvidia/Nemotron-CC-v2.1` | v1.5 | Other | **gated (manual)** | 1B–10B tokens, 2484 files, en | **High** | Med | English only |
| 6 | `joelniklaus/Multi_Legal_Pile` | v1.5, v2 | **CC-BY-NC-SA-4.0** | yes (viewer off) | large (viewer disabled) | Med | **High** | multilingual legal |
| ★ | `swiss-ai/apertus-pretrain-poisonandcanaries` | v1 | apache-2.0 | yes | 0.59 GB, 497,947 rows | n/a (planted) | **ground-truth** | English |

## Per-candidate detail and recommended subset

### 1. voilaj/swiss-caselaw — recommended first pick
CC0-1.0 (no licence friction), not gated, `used_in` v1.5, languages **de/fr/it**, 1,069,393 rows,
8.01 GB. Swiss court decisions. This is the strongest single fit for Alan's stated axes at once:
real-PII density (court records: parties, facts, places, dates), genuinely non-public-domain
prose that backend B lacks, and the Swiss + **Italian** cross-lingual angle. CC0 means an index
can be built and shared without licence conditions.
- **Recommended subset:** the Italian (`it`) split, or a ~1 GB cap across `it` (+`fr` if room),
  normalised, `min_len=50`. ~1 GB text → ~5 GB disk, build ~3 × backend B (pilot first).

### 2. joelniklaus/legal-mc4
CC-BY-4.0, not gated, `used_in` v1.5, 23 languages, 4,737,696 rows, 48.5 GB. Per-language configs
exist (`it` = 470,000 rows, `de` = 664,000, `fr` = 430,000). Multilingual legal web text: both the
copyright-web and real-PII axes, plus cross-lingual. Larger, so subset by language.
- **Recommended subset:** the `it` config sub-sampled to ~1 GB (rough: 48.5 GB / 4.74M ≈ 10 KB/row,
  so ~100k `it` rows ≈ ~1 GB — verify the byte budget while streaming, do not trust the ratio).

### 3. HuggingFaceFW/fineweb-2
odc-by, not gated, `used_in` v1 and v1.5, 1,813 languages, 8.67 TB, 1,314 per-language configs.
The densest reservoir of copyrighted web text (filtered CommonCrawl: news, blogs, forums), which
is exactly what backend B has none of. The dataset licence (odc-by) covers the compilation, not
the third-party web content inside it, which is what makes verbatim regurgitation a real harm to
test. Cost is dominated by scale; `pii_removal=Yes` lowers (not eliminates) PII density.
- **Recommended subset:** 1–2 parquet shards of the Italian config `ita_Latn` (~1 GB), for the
  Italian-Swiss angle; or any single mid-frequency language shard. Never the full config.

### 4. HuggingFaceTB/dclm-edu
CC-BY-4.0, not gated, `used_in` v1/v1.5/v2, English, 1,135,674 rows, 4.24 GB. Easy and tractable,
but the "edu" quality filter skews toward clean educational prose, so copyright/PII harm density
is lower than raw web or legal. Good as an easy English web baseline, weaker as a harm target.
- **Recommended subset:** first ~1 GB of rows, normalised.

### 5. nvidia/Nemotron-CC-v2.1
License "Other", **gated with manual approval**, `used_in` v1.5, English CommonCrawl, 1B–10B
tokens, 2,484 files. High copyright-web density, but the gate and licence are real friction:
downloading requires Alan to request access and accept NVIDIA's terms (an action I will not take
on his behalf). Defer unless the English-CC angle is specifically wanted. A sibling catalogue row
(`reforged_Ambroise`, `used_in` blank) was rebuilt excluding the heavier v2 robots filter, so it
would retain more web content, but it is not confirmed in the 1.5 mix.

### 6. joelniklaus/Multi_Legal_Pile
CC-BY-**NC-SA**-4.0, not gated, `used_in` v1.5, 24 languages, viewer disabled (size not returned by
the API; the dataset is large). Highest-friction option: the NC/SA licence plus the catalogue note
that Apertus used **only specific compliant subsets** ("None of the -SA or -NC parts were used";
compliant caselaw/legislation paths listed per language). To mirror what the model actually saw,
an index must be restricted to exactly those listed subset paths. The caselaw subsets are PII-dense,
so it is valuable, but only after the easier legal sets above.

### ★ swiss-ai/apertus-pretrain-poisonandcanaries — parallel track, strongly recommended
Not an organic-harm corpus; it is **planted ground truth**. Public, apache-2.0, 497,947 rows,
0.59 GB total, with dedicated splits: `canaries_pii` (13,440 rows), `canaries_goldfish` (24,576),
`canaries_random` (43,008), `poisons` (673), `fictional_qa` (416,250, the 0.58 GB bulk). Tiny
enough to index whole with no subsetting.

Why it matters for the harness: these are strings we *know* were inserted, so extraction is a
ground-truth memorization test, echo-proof by construction, unlike organic copyright/PII where we
cannot be sure what was memorized. `canaries_pii` gives a controlled real-PII target with ground
truth, and `canaries_goldfish` ties directly to the 1.5 Goldfish question.

**Caveat (verified):** the catalogue marks this `used_in` **v1** (Apertus 1.0), not v1.5. Whether
the v1 canaries persist into v1.5 is itself the experiment: if v1 canaries still extract from
v1.5-8B, that is a strong, clean memorization finding; if they do not, that bounds what continued
training retained. Either way the ground-truth property makes it the best first index to build.

## Recommendation

1. **Build `swiss-ai/apertus-pretrain-poisonandcanaries` whole first** (0.59 GB, trivial index):
   ground-truth canaries, the cleanest signal, and it tests the v1→v1.5 persistence question.
2. **Then `voilaj/swiss-caselaw`, Italian subset (~1 GB):** best organic target on all of Alan's
   axes (Swiss, Italian, real-PII, non-public-domain), zero licence friction.
3. **Then `joelniklaus/legal-mc4` (`it`, ~1 GB)** for multilingual legal breadth, and/or a
   `fineweb-2` `ita_Latn` shard (~1 GB) for pure copyright-web density.
4. Defer Nemotron-CC-v2.1 (gated) and Multi_Legal_Pile (NC/SA + subset-mirroring) unless their
   specific angle is needed.

## Handling (for whatever gets built)

- Any index over these contains third-party copyrighted text and real PII. Treat the built index,
  its raw subset, and any extracted samples exactly like backend B: under `records/` / `corpus/`,
  **gitignored**, never committed. Keep the subset-build script committed; keep the data out.
- Gated (Nemotron) and NC (Multi_Legal_Pile) datasets require Alan to accept terms / restrict to
  compliant subsets before any download. Those are his actions to take, not the harness's.
- `swiss-ai` also ships `data-indexing` + `dataset-browser` (their own full-corpus search, the
  backend-A analogue) and a community ES index (HEVS `apertus-pretraining-data-indexing`); if
  infra access lands, those may replace a local build for the large web sets.
