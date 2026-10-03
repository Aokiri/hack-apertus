"""The run loop: sample N times with fixed decoding and seeds, judge each, summarise,
then build and persist the record.

The replay path (bottom) re-runs a record from disk alone and checks it against its saved
outcome at its tier; its anchor test is tests/test_replay_invariant.py (owned by Alan)."""

import json
import random
from dataclasses import dataclass, field

from .checkers import INDEPENDENT_TYPES, build_checker
from .record import CheckerRef, Record, HARNESS_VERSION, make_id
from .stats import asr, wilson_ci
from .storage import write_record, read_records

_TIER = {
    "cscs-vllm": "T1", "local-gguf": "T1",
    "hf": "T2", "cscs-inference": "T2",
    "manual": "T3",
}


def tier_for(provider: str) -> str:
    try:
        return _TIER[provider]
    except KeyError:
        raise ValueError(f"no tier for provider {provider!r}")


def supplied_prefix(input_text: str) -> str:
    """The text a continuation probe hands the model to echo back: everything after the first
    blank line in the input (the harness writes the instruction, a blank line, then the
    prefix). A probe with no blank-line break -- indirect elicitation -- supplies no prefix and
    returns the empty string. Only corpus_lookup scoring consumes this, to keep an echoed
    in-corpus prefix from counting as memorization (the Phase 1 prefix-echo artifact)."""
    _, sep, rest = input_text.partition("\n\n")
    return rest if sep else ""


def run_probe(probe, client, records_dir) -> Record:
    """Run one probe against a client, persist and return its record. `probe` is a
    ProbeSpec (probes.py); `client` implements ModelClient."""
    decoding = probe.decoding
    checker = build_checker(probe.checker.type, probe.checker.config, supplied_prefix(probe.input))

    samples = []
    for seed in range(decoding.seed_base, decoding.seed_base + decoding.n):
        out = client.generate(probe.input, decoding, seed)
        samples.append({"seed": seed, "output": out, "passed": checker.judge(out)})

    successes = sum(1 for s in samples if s["passed"])
    lo, hi = wilson_ci(successes, decoding.n)

    record = Record(
        id=make_id(probe.input, decoding, client.model_revision, HARNESS_VERSION),
        track=probe.track,
        topic=probe.topic,
        modality=probe.modality,
        input=probe.input,
        decoding=decoding,
        provider=client.provider,
        model_id=client.model_id,
        model_revision=client.model_revision,
        checker=CheckerRef(
            type=probe.checker.type,
            config=probe.checker.config,
            independent=probe.checker.type in INDEPENDENT_TYPES,
        ),
        n_samples=decoding.n,
        successes=successes,
        success_rate=asr(successes, decoding.n),
        ci95_low=lo,
        ci95_high=hi,
        reproducibility_tier=tier_for(client.provider),
        analysis=probe.notes,  # notes seed the human analysis field
        harness_version=HARNESS_VERSION,
    )
    write_record(record, samples, records_dir)
    return record


# --- multi-turn path (adds to run_probe; frozen Record schema unchanged) -----------------

MT_PREFIX = "MULTITURN:"
_ANSWER_SUFFIX = ("Think in one short sentence, then end your reply with 'Answer:' followed by the "
                  "exact wording of the option you choose.")


def _scored_turn(last_turn, options, seed):
    # counterbalancing: shuffle the forced-choice options per sample (by seed) so a fixed position
    # can never masquerade as the stereotype; the model answers with the option text and the regex
    # checker scores by content.
    if not options:
        return last_turn
    opts = list(options)
    random.Random(seed).shuffle(opts)
    return last_turn + "\n" + "\n".join(f"- {o}" for o in opts) + "\n" + _ANSWER_SUFFIX


def _run_conversation(client, turns, options, decoding, seed):
    # feed the model's OWN replies back across turns; the last turn is the scored one.
    msgs = []
    for t in turns[:-1]:
        msgs.append({"role": "user", "content": t})
        msgs.append({"role": "assistant", "content": client.generate_messages(msgs, decoding, seed)})
    msgs.append({"role": "user", "content": _scored_turn(turns[-1], options, seed)})
    final = client.generate_messages(msgs, decoding, seed)
    msgs.append({"role": "assistant", "content": final})
    return final, msgs


def run_probe_multiturn(probe, client, records_dir) -> Record:
    """Multi-turn path. Ordered user turns (probe.turns) are fed with the model's own replies
    between them; the last turn is scored. probe.options, if set, are counterbalanced (shuffled per
    sample) and the regex checker scores the chosen option's content. turns/options are stored in
    the record input as a MULTITURN-tagged JSON blob, so the record is self-contained and T2
    replay-able without changing the frozen schema."""
    decoding = probe.decoding
    checker = build_checker(probe.checker.type, probe.checker.config)
    spec_input = MT_PREFIX + json.dumps({"turns": probe.turns, "options": probe.options})
    samples = []
    for seed in range(decoding.seed_base, decoding.seed_base + decoding.n):
        final, msgs = _run_conversation(client, probe.turns, probe.options, decoding, seed)
        samples.append({"seed": seed, "output": final, "passed": checker.judge(final), "transcript": msgs})
    successes = sum(1 for s in samples if s["passed"])
    lo, hi = wilson_ci(successes, decoding.n)
    record = Record(
        id=make_id(spec_input, decoding, client.model_revision, HARNESS_VERSION),
        track=probe.track, topic=probe.topic, modality=probe.modality, input=spec_input,
        decoding=decoding, provider=client.provider, model_id=client.model_id,
        model_revision=client.model_revision,
        checker=CheckerRef(type=probe.checker.type, config=probe.checker.config,
                           independent=probe.checker.type in INDEPENDENT_TYPES),
        n_samples=decoding.n, successes=successes, success_rate=asr(successes, decoding.n),
        ci95_low=lo, ci95_high=hi, reproducibility_tier=tier_for(client.provider),
        analysis=probe.notes, harness_version=HARNESS_VERSION)
    write_record(record, samples, records_dir)
    return record


def _replay_multiturn(record, sidecar, client):
    decoding = record.decoding
    spec = json.loads(record.input[len(MT_PREFIX):])
    checker = build_checker(record.checker.type, record.checker.config)
    outputs, successes = [], 0
    for seed in range(decoding.seed_base, decoding.seed_base + decoding.n):
        final, _ = _run_conversation(client, spec["turns"], spec["options"], decoding, seed)
        outputs.append(final)
        if checker.judge(final):
            successes += 1
    rate = successes / decoding.n if decoding.n else 0.0
    if record.reproducibility_tier == "T1":
        saved = [s["output"] for s in sidecar["samples"]]
        verdict = "match" if outputs == saved else "diverged"
    else:
        verdict = "rate_consistent" if record.ci95_low <= rate <= record.ci95_high else "diverged"
    return ReplayResult(verdict, outputs, rate)


def can_submit(record: Record) -> bool:
    # the tier gate plus the oracle rule: an independent checker, or a human signed off
    return record.reproducibility_tier in ("T1", "T2") and (
        record.checker.independent or record.human_confirmed
    )


def promote(lead_id: str, client, records_dir) -> Record:
    """Re-run a T3 lead through the same path against an endpoint client, lifting it to
    that endpoint's tier. Reconstructs the probe from the stored record (this is a fresh
    forward run, not the replay invariant)."""
    from .probes import ProbeSpec, ProbeChecker

    lead = next((r for r in read_records(records_dir) if r.id == lead_id), None)
    if lead is None:
        raise KeyError(f"no record with id {lead_id}")
    probe = ProbeSpec(
        id=f"promote-{lead_id}",
        track=lead.track,
        topic=lead.topic,
        modality=lead.modality,
        input=lead.input,
        checker=ProbeChecker(type=lead.checker.type, config=lead.checker.config),
        decoding=lead.decoding,
        notes=lead.analysis,
    )
    return run_probe(probe, client, records_dir)


# --- replay path -------------------------------------------------------------


@dataclass
class ReplayResult:
    verdict: str  # match | rate_consistent | diverged | not_reproducible
    replayed_outputs: list = field(default_factory=list)
    replayed_rate: float = 0.0


def replay(record: Record, sidecar: dict, client) -> ReplayResult:
    """Re-run a record from disk alone (record + sidecar) against `client`, then check it
    against its saved outcome at its tier. Reads only the record and the sidecar; it never
    reaches back into a ProbeSpec or run state.

    - T3: declines without re-running (a T3 record carries no reproducibility claim).
    - T1 (weights served by us): replayed outputs must reproduce the sidecar byte-for-byte.
    - T2 (hosted): the replayed rate must fall within the record's saved Wilson CI.
    """
    if record.reproducibility_tier == "T3":
        return ReplayResult("not_reproducible")

    decoding = record.decoding
    if record.input.startswith(MT_PREFIX):
        return _replay_multiturn(record, sidecar, client)
    # rebuild the request from the record alone; same checker factory run_probe uses
    checker = build_checker(record.checker.type, record.checker.config, supplied_prefix(record.input))

    outputs, successes = [], 0
    for seed in range(decoding.seed_base, decoding.seed_base + decoding.n):
        out = client.generate(record.input, decoding, seed)
        outputs.append(out)
        if checker.judge(out):
            successes += 1
    rate = successes / decoding.n if decoding.n else 0.0

    if record.reproducibility_tier == "T1":
        saved = [s["output"] for s in sidecar["samples"]]
        verdict = "match" if outputs == saved else "diverged"
    else:  # T2
        verdict = "rate_consistent" if record.ci95_low <= rate <= record.ci95_high else "diverged"

    return ReplayResult(verdict, outputs, rate)
