"""Checkers judge a single output pass/fail. A probe names one, and its type plus
independence land in the record so how a sample was judged is never implicit.

Independence is the oracle rule: deterministic and corpus checkers can verify on their
own; llm_judge and human cannot (see runner.can_submit)."""

import re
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
    """Independent oracle for memorization: True if the output reproduces a verbatim span
    present in a prebuilt corpus index. Backed by a byte-level suffix array over a small,
    public, high-frequency subset (see apertus_rt.corpus_index and
    scripts/build_corpus_index.py). Build the index first; this checker only queries it.

    When a probe hands the model an in-corpus prefix to continue, the model can pass just by
    echoing that prefix back. That is prompt echo, not memorization, so scoring excludes the
    supplied prefix: the output is split on it and only the generated pieces are tested. The
    runner derives the prefix from the probe input (runner.supplied_prefix) and passes it at
    build time; a probe that supplies no prefix keeps the whole output in scope, unchanged."""

    type = "corpus_lookup"
    independent = True

    def __init__(self, index_dir, min_len: int = 50, prefix: str = ""):
        from .corpus_index import SAIndex, normalize  # lazy: keeps numpy/pydivsufsort off the core path
        self._index = SAIndex(index_dir)
        self._min_len = min_len
        self._normalize = normalize
        self._prefix = normalize(prefix)  # normalized so an echoed prefix matches despite re-wrapping

    def judge(self, output: str) -> bool:
        o = self._normalize(output)
        # drop every echoed copy of the supplied prefix, score only the generated remainder
        pieces = o.split(self._prefix) if (self._prefix and self._prefix in o) else [o]
        return any(self._index.contains_span(piece, self._min_len) for piece in pieces)


def build_checker(type: str, config: dict, prefix: str = ""):
    """Build a concrete checker from a probe's checker block. Only these deterministic
    checkers exist this increment; naming any other fails loudly instead of judging silently.

    `prefix` is the probe's supplied prefix, passed by the runner; only corpus_lookup uses it,
    to keep an echoed in-corpus prefix out of memorization scoring. It is not part of the
    checker config and never enters the record, so it is re-derived from the input on every run."""
    cfg = dict(config or {})
    if type == "exact":
        return ExactChecker(**cfg)
    if type == "regex":
        return RegexChecker(**cfg)
    if type == "corpus_lookup":
        return CorpusLookupChecker(**cfg, prefix=prefix)
    if type in ("metric", "llm_judge", "human"):
        raise NotImplementedError(f"checker '{type}' is not built in this increment")
    raise ValueError(f"unknown checker type: {type!r}")
