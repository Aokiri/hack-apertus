"""The run loop: sample N times with fixed decoding and seeds, judge each, summarise,
then build and persist the record.

The replay path is intentionally not here yet; the anchor test for the replay invariant
is the operator's. See the marked seam at the bottom."""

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


def run_probe(probe, client, records_dir) -> Record:
    """Run one probe against a client, persist and return its record. `probe` is a
    ProbeSpec (probes.py); `client` implements ModelClient."""
    decoding = probe.decoding
    checker = build_checker(probe.checker.type, probe.checker.config)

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


# --- replay seam -------------------------------------------------------------
# Reserved: reconstruct a run from a stored record and re-execute to verify the replay
# invariant. Not implemented in this increment; the anchor test is the operator's, and no
# replay code is written until it lands.
def replay(record: Record):  # pragma: no cover
    raise NotImplementedError(
        "replay path reserved; anchor test pending (owner: operator)"
    )
