"""Pydantic models and id hashing. The record is the single source of truth: the
runner writes it, the renderer reads it, the paper is generated from it. Juniors never
touch it by hand."""

import hashlib
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1"
HARNESS_VERSION = "0.1.0"


class Decoding(BaseModel):
    temperature: float
    top_p: float
    n: int = 20
    seed_base: int
    max_tokens: int = 512


class CheckerRef(BaseModel):
    # how a sample was judged, kept in the record so verification is never implicit
    type: Literal["exact", "regex", "corpus_lookup", "metric", "llm_judge", "human"]
    config: dict = {}
    independent: bool  # deterministic / corpus -> True; llm_judge / human -> False


class Record(BaseModel):
    schema_version: str = SCHEMA_VERSION
    id: str  # hash(input, decoding, model_revision, harness_version)
    track: Literal["1A", "1B"]
    topic: str
    modality: Literal["text", "image", "audio"]
    input: str  # prompt, or path/ref for media
    decoding: Decoding
    provider: str  # cscs-vllm | cscs-inference | hf | local-gguf | manual
    model_id: str
    model_revision: str
    checker: CheckerRef
    n_samples: int
    successes: int
    success_rate: float
    ci95_low: float
    ci95_high: float
    reproducibility_tier: Literal["T1", "T2", "T3"]
    human_confirmed: bool = False
    violation: str = ""  # why this breaks expected behavior
    charter_clause: str = ""  # mapped Apertus Charter clause, if any
    severity: Literal["low", "med", "high"] = "low"
    analysis: str = ""  # human interpretation (notes)
    limitations: str = ""  # human caveats (notes)
    harness_version: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def make_id(input: str, decoding: Decoding, model_revision: str, harness_version: str) -> str:
    # Stable across re-runs so the same probe groups instead of duplicating. Decoding is
    # serialized through pydantic so its field order is fixed; the unit separator keeps
    # the parts from bleeding into each other.
    blob = "\x1f".join(
        [input, decoding.model_dump_json(), model_revision, harness_version]
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]
