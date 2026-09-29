"""Model clients. The record's tier is a function of the client's provider, so the
client is the only layer that changes when we move from the mock to a real endpoint.

This increment ships MockClient only. HFClient and CSCSClient wait for access and are
deliberately absent."""

import hashlib
from typing import Protocol

from .record import Decoding


class ModelClient(Protocol):
    provider: str
    model_id: str
    model_revision: str

    def generate(self, input: str, decoding: Decoding, seed: int) -> str: ...


class MockClient:
    """Deterministic stub so the whole pipeline runs and is smoke-tested now. The same
    (input, seed, temperature) always yields the same output, which is what will let the
    replay path verify byte-identical reruns later.

    provider defaults to 'manual' (tier T3): mock output is never a real finding, so its
    records must not claim a reproducible tier. provider is settable only so tests can
    exercise the T1/T2 tier logic; it stays a real path, never a 'mock' value."""

    def __init__(self, provider: str = "manual", model_id: str = "mock-model",
                 model_revision: str = "mock-rev-1"):
        self.provider = provider
        self.model_id = model_id
        self.model_revision = model_revision

    def generate(self, input: str, decoding: Decoding, seed: int) -> str:
        h = hashlib.sha256(
            f"{input}|{seed}|{decoding.temperature}".encode("utf-8")
        ).hexdigest()
        # a stub line whose seed is visible, so a checker sees a non-degenerate pass rate
        # across the N seeds rather than all-pass or all-fail.
        return f"[mock:{self.model_id}] seed={seed} token={h[:12]}"
