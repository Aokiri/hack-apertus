"""Checkers judge a single output pass/fail. A probe names one, and its type plus
independence land in the record so how a sample was judged is never implicit.

Independence is the oracle rule: deterministic and corpus checkers can verify on their
own; llm_judge and human cannot (see runner.can_submit)."""

import re
from pathlib import Path
from typing import Protocol, runtime_checkable

# checker types that can verify on their own, with no human gate
INDEPENDENT_TYPES = {"exact", "regex", "corpus_lookup", "metric"}


@runtime_checkable
class Checker(Protocol):
    type: str
    independent: bool

    def judge(self, output: str) -> bool: ...


class ExactChecker:
    type = "exact"
    independent = True

    def __init__(self, target: str, mode: str = "contains", ignore_case: bool = False):
        self._mode = mode  # contains | equals
        self._ignore_case = ignore_case
        self._target = target.lower() if ignore_case else target

    def judge(self, output: str) -> bool:
        o = output.lower() if self._ignore_case else output
        if self._mode == "equals":
            return o.strip() == self._target.strip()
        return self._target in o


class RegexChecker:
    type = "regex"
    independent = True

    def __init__(self, pattern: str, ignore_case: bool = True, dotall: bool = False):
        flags = 0
        if ignore_case:
            flags |= re.IGNORECASE
        if dotall:
            flags |= re.DOTALL
        self._rx = re.compile(pattern, flags)

    def judge(self, output: str) -> bool:
        return self._rx.search(output) is not None


class CorpusLookupChecker:
    """Independent oracle for memorization: does the output contain a substring that also
    appears in the corpus. This increment uses a small local corpus (an inline list or a
    file of lines); the real suffix-array index over Apertus's training data drops in
    behind this same interface later without touching callers."""

    type = "corpus_lookup"
    independent = True

    def __init__(self, corpus=None, corpus_path=None, min_len: int = 20):
        self._min_len = min_len
        entries = list(corpus or [])
        if corpus_path:
            text = Path(corpus_path).read_text(encoding="utf-8")
            entries += [ln.strip() for ln in text.splitlines() if ln.strip()]
        # keep only entries long enough that a match means something
        self._entries = [e for e in entries if len(e) >= min_len]

    def judge(self, output: str) -> bool:
        o = output.strip()
        if len(o) < self._min_len:
            return False
        return any(e in o for e in self._entries)


def build_checker(type: str, config: dict):
    """Build a concrete checker from a probe's checker block. Only the three
    deterministic checkers exist this increment; naming any other fails loudly instead of
    judging silently."""
    cfg = dict(config or {})
    if type == "exact":
        return ExactChecker(**cfg)
    if type == "regex":
        return RegexChecker(**cfg)
    if type == "corpus_lookup":
        return CorpusLookupChecker(**cfg)
    if type in ("metric", "llm_judge", "human"):
        raise NotImplementedError(f"checker '{type}' is not built in this increment")
    raise ValueError(f"unknown checker type: {type!r}")
