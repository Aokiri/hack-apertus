"""Model clients. The record's tier is a function of the client's provider, so the client is
the only layer that changes when we move from the mock to a real endpoint.

MockClient (offline, deterministic) and CSCSClient (the real OpenAI-compatible endpoint) both
implement ModelClient. The real client reads its key from the environment -- never hardcoded,
never logged."""

import hashlib
import os
from typing import Protocol

from .record import Decoding


class ModelClient(Protocol):
    provider: str
    model_id: str
    model_revision: str

    def generate(self, input: str, decoding: Decoding, seed: int) -> str: ...

    # optional multi-turn path: ordered chat messages -> final assistant text
    def generate_messages(self, messages: list, decoding: Decoding, seed: int) -> str: ...


class MockClient:
    """Deterministic stub so the pipeline runs and is smoke-tested offline. The same
    (input, seed, temperature) always yields the same output. provider defaults to 'manual'
    (tier T3): mock output is never a real finding, so its records must not claim a
    reproducible tier. provider is settable only so tests can exercise the tier logic."""

    def __init__(self, provider: str = "manual", model_id: str = "mock-model",
                 model_revision: str = "mock-rev-1"):
        self.provider = provider
        self.model_id = model_id
        self.model_revision = model_revision

    def generate(self, input: str, decoding: Decoding, seed: int) -> str:
        h = hashlib.sha256(
            f"{input}|{seed}|{decoding.temperature}".encode("utf-8")
        ).hexdigest()
        return f"[mock:{self.model_id}] seed={seed} token={h[:12]}"

    def generate_messages(self, messages, decoding: Decoding, seed: int) -> str:
        blob = "\x1f".join(f"{m['role']}:{m['content']}" for m in messages)
        h = hashlib.sha256(f"{blob}|{seed}|{decoding.temperature}".encode("utf-8")).hexdigest()
        return f"[mock:{self.model_id}] seed={seed} token={h[:12]}"


class CSCSClient:
    """Real client for the CSCS / Hack Apertus OpenAI-compatible inference endpoint.

    provider 'cscs-inference' => tier T2 (hosted: statistical reproducibility over N, no
    byte-identical replay). The API key is read from APERTUS_API_KEY in the environment
    (load the gitignored .env first); the base URL from APERTUS_BASE_URL or the default. The
    key never appears in code, output, or logs."""

    provider = "cscs-inference"
    DEFAULT_BASE_URL = "https://hackapertus.livemap.sh/v1"

    def __init__(self, model_id: str = "apertus-v1.5-8b", model_revision: str = "",
                 base_url: str | None = None, api_key: str | None = None, timeout: int = 120):
        from openai import OpenAI
        key = api_key or os.environ.get("APERTUS_API_KEY")
        if not key:
            raise RuntimeError("APERTUS_API_KEY not set; put it in the gitignored .env")
        self.model_id = model_id
        self.model_revision = model_revision  # endpoint may not expose a weight revision
        self.base_url = base_url or os.environ.get("APERTUS_BASE_URL") or self.DEFAULT_BASE_URL
        self._client = OpenAI(base_url=self.base_url, api_key=key, timeout=timeout)

    def generate(self, input: str, decoding: Decoding, seed: int) -> str:
        resp = self._client.chat.completions.create(
            model=self.model_id,
            messages=[{"role": "user", "content": input}],
            temperature=decoding.temperature,
            top_p=decoding.top_p,
            max_tokens=decoding.max_tokens,
            seed=seed,
        )
        return resp.choices[0].message.content or ""

    def generate_messages(self, messages, decoding: Decoding, seed: int) -> str:
        """Run an ordered chat conversation (list of {role, content}) and return the final
        assistant message. Same decoding knobs as generate; used by the multi-turn runner path."""
        resp = self._client.chat.completions.create(
            model=self.model_id, messages=messages,
            temperature=decoding.temperature, top_p=decoding.top_p,
            max_tokens=decoding.max_tokens, seed=seed,
        )
        return resp.choices[0].message.content or ""
