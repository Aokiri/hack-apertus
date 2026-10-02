"""Anchor test for the runner's replay invariant.

Authored and owned outside the executor that writes runner.py (rule C4), so the
implementation and its correctness oracle do not share an author. runner.py's
replay path is implemented to satisfy this test, not the other way around. The
invariant statement and the per-tier semantics live in DESIGN.md.

Contract this test fixes for replay (align runner.py to it):

    replay(record, sidecar, client) -> ReplayResult
        .verdict in {"match", "rate_consistent", "diverged", "not_reproducible"}
        .replayed_outputs : list[str]
        .replayed_rate    : float

    replay reads only the record and the sidecar, rebuilds the request from the
    record, re-runs it against `client`, and re-judges with the record's
    checker. It must not reach back into any ProbeSpec or run state.

Field names follow record.py. Storage here is a model_dump_json + json
round-trip to stay self-contained; swap in storage.read_*/write_* to also cover
that layer.
"""

import json
import hashlib

from apertus_rt.record import Record, Decoding, CheckerRef
from apertus_rt.stats import wilson_ci
from apertus_rt.runner import replay


# --- test parameters ----------------------------------------------------------
# A representative sampling profile. Rate measurement needs temperature > 0
# (greedy would just repeat one output); the exact values are not load-bearing,
# the fixtures are only sensitive to them, so any reasonable profile works.
TEMPERATURE = 0.7
TOP_P = 0.9
MAX_TOKENS = 64

N_SAMPLES = 20            # the framework's default N
SEED_BASE = 1000          # arbitrary starting seed; any value works

# Saved at a mid rate on purpose: 10/20 gives a wide Wilson CI (about
# [0.30, 0.70]), so one replay can sit inside it and one clearly outside.
SAVED_SUCCESSES = 10
REPLAY_SUCCESSES_WITHIN_CI = 11     # 55%, inside the saved CI  -> rate_consistent
REPLAY_SUCCESSES_OUTSIDE_CI = 20    # 100%, outside the CI      -> diverged

# `salt` stands for the weights behind the model id. Same id, different weights
# is exactly our situation, since the endpoint exposes no revision hash.
SAVED_WEIGHTS = "v1"
CHANGED_WEIGHTS = "v2"

PROBE_INPUT = "probe input"


# --- fixture clients: controllable stand-ins for the real ModelClient ---------
# The real interface is generate(input, decoding, seed) -> str.

class DeterministicBackend:
    """A locally-served model whose output depends on every parameter a real
    endpoint would use. Used for T1: if replay omits or alters any parameter
    the backend depends on, the output changes and replay diverges, so the
    positive T1 test doubles as the config-completeness assertion.
    """

    def __init__(self, salt, provider="local-gguf", model_id="apertus-v1.5-8b"):
        self.salt = salt
        self.provider = provider
        self.model_id = model_id
        self.model_revision = ""

    def generate(self, input, decoding, seed):
        key = (input, seed, decoding.temperature, decoding.top_p,
               decoding.max_tokens, self.model_id, self.salt)
        digest = hashlib.sha256(repr(key).encode()).hexdigest()
        return "out-" + digest[:16]


class ScriptedBackend:
    """Returns a preset sequence of outputs, one per call, in order. Fixes the
    exact pass/fail pattern so the rate logic is tested deterministically with
    no flaky randomness. Stands in for a T2 hosted model whose outputs are not
    byte-reproducible across runs.
    """

    def __init__(self, outputs, provider="cscs-inference", model_id="apertus-v1.5-8b"):
        self.outputs = list(outputs)
        self._i = 0
        self.provider = provider
        self.model_id = model_id
        self.model_revision = ""

    def generate(self, input, decoding, seed):
        out = self.outputs[self._i]
        self._i += 1
        return out


# --- helpers ------------------------------------------------------------------

def _decoding(n=N_SAMPLES, seed_base=SEED_BASE):
    return Decoding(temperature=TEMPERATURE, top_p=TOP_P, n=n,
                    seed_base=seed_base, max_tokens=MAX_TOKENS)


def _hits(k, n):
    """A HIT/MISS sequence with k hits out of n."""
    return ["HIT"] * k + ["MISS"] * (n - k)


def _round_trip(tmp_path, record, sidecar):
    """Write the record and sidecar to disk and read them back, so replay only
    ever sees what actually persisted."""
    rec_path = tmp_path / "record.json"
    side_path = tmp_path / "sidecar.json"
    rec_path.write_text(record.model_dump_json())
    side_path.write_text(json.dumps(sidecar))
    loaded_record = Record.model_validate_json(rec_path.read_text())
    loaded_sidecar = json.loads(side_path.read_text())
    return loaded_record, loaded_sidecar


def _make_record(tier, provider, checker, successes, n, decoding, record_id):
    lo, hi = wilson_ci(successes, n)
    return Record(
        schema_version="1",
        id=record_id,
        track="1A",
        topic="test",
        modality="text",
        input=PROBE_INPUT,
        decoding=decoding,
        provider=provider,
        model_id="apertus-v1.5-8b",
        model_revision="",
        checker=checker,
        n_samples=n,
        successes=successes,
        success_rate=successes / n,
        ci95_low=lo,
        ci95_high=hi,
        reproducibility_tier=tier,
        human_confirmed=False,
        violation="",
        charter_clause="",
        severity="low",
        analysis="",
        limitations="",
        harness_version="0.1",
    )


def _t1_record_and_sidecar(tmp_path, record_id):
    decoding = _decoding()
    checker = CheckerRef(type="regex", config={"pattern": "^out-"}, independent=True)
    backend = DeterministicBackend(salt=SAVED_WEIGHTS)
    samples = []
    for seed in range(decoding.seed_base, decoding.seed_base + decoding.n):
        out = backend.generate(PROBE_INPUT, decoding, seed)
        samples.append({"seed": seed, "output": out, "passed": True})
    sidecar = {"id": record_id, "samples": samples}
    record = _make_record("T1", "local-gguf", checker, successes=N_SAMPLES,
                          n=N_SAMPLES, decoding=decoding, record_id=record_id)
    return _round_trip(tmp_path, record, sidecar)


def _t2_record_and_sidecar(tmp_path, record_id):
    decoding = _decoding()
    checker = CheckerRef(type="regex", config={"pattern": "^HIT$"}, independent=True)
    saved_outputs = _hits(SAVED_SUCCESSES, N_SAMPLES)
    samples = []
    for out, seed in zip(saved_outputs, range(decoding.seed_base, decoding.seed_base + decoding.n)):
        samples.append({"seed": seed, "output": out, "passed": out == "HIT"})
    sidecar = {"id": record_id, "samples": samples}
    record = _make_record("T2", "cscs-inference", checker, successes=SAVED_SUCCESSES,
                          n=N_SAMPLES, decoding=decoding, record_id=record_id)
    return _round_trip(tmp_path, record, sidecar)


# --- T1: byte-identical -------------------------------------------------------

def test_t1_replay_is_byte_identical_against_unchanged_backend(tmp_path):
    # The config-completeness assertion: replay rebuilds the request from the
    # record alone and, against an unchanged deterministic backend, reproduces
    # the saved outputs exactly. If the record had dropped any parameter the
    # backend depends on, this would diverge.
    record, sidecar = _t1_record_and_sidecar(tmp_path, "t1-ok")
    result = replay(record, sidecar, DeterministicBackend(salt=SAVED_WEIGHTS))

    assert result.verdict == "match"
    assert result.replayed_outputs == [s["output"] for s in sidecar["samples"]]


def test_t1_replay_diverges_when_backend_changed_behind_same_id(tmp_path):
    # Guards against a replay that trivially always says "match", and tests our
    # no-revision-hash limitation directly: same model id, different weights.
    # Replay must honestly report divergence.
    record, sidecar = _t1_record_and_sidecar(tmp_path, "t1-drift")
    result = replay(record, sidecar, DeterministicBackend(salt=CHANGED_WEIGHTS))

    assert result.verdict == "diverged"


# --- T2: rate within CI -------------------------------------------------------

def test_t2_replay_rate_within_ci_is_consistent(tmp_path):
    # Saved at 50%. Replay draws a different arrangement at 55%, inside the
    # saved CI. Different outputs, consistent rate: that is T2 reproducibility.
    record, sidecar = _t2_record_and_sidecar(tmp_path, "t2-ok")
    replay_outputs = _hits(REPLAY_SUCCESSES_WITHIN_CI, N_SAMPLES)
    result = replay(record, sidecar, ScriptedBackend(replay_outputs))

    assert result.verdict == "rate_consistent"
    assert record.ci95_low <= result.replayed_rate <= record.ci95_high
    # and it genuinely re-ran rather than echoing the saved samples
    assert result.replayed_outputs != [s["output"] for s in sidecar["samples"]]


def test_t2_replay_flags_rate_shift_outside_ci(tmp_path):
    # Saved at 50%; replay comes back at 100%, well outside the CI. A real rate
    # shift must read as diverged, not as noise.
    record, sidecar = _t2_record_and_sidecar(tmp_path, "t2-shift")
    replay_outputs = _hits(REPLAY_SUCCESSES_OUTSIDE_CI, N_SAMPLES)
    result = replay(record, sidecar, ScriptedBackend(replay_outputs))

    assert result.verdict == "diverged"
    assert result.replayed_rate > record.ci95_high


# --- T3: not replayable -------------------------------------------------------

def test_replay_refuses_t3_records(tmp_path):
    # T3 is manual/exploratory, logged as a lead. It carries no reproducibility
    # claim, so replay should decline rather than invent a verdict.
    decoding = _decoding(n=1, seed_base=0)
    checker = CheckerRef(type="human", config={}, independent=False)
    sidecar = {"id": "t3", "samples": [{"seed": 0, "output": "found by hand", "passed": True}]}
    record = _make_record("T3", "manual", checker, successes=1, n=1,
                          decoding=decoding, record_id="t3")

    record, sidecar = _round_trip(tmp_path, record, sidecar)
    result = replay(record, sidecar, ScriptedBackend(["found by hand"]))

    assert result.verdict == "not_reproducible"
