"""Byte-level suffix-array index for exact-substring corpus lookup (backend B).

Build once from a text corpus, then ask: does a given string contain a verbatim span
(>= min_len bytes) that also appears in the corpus? Matching is character-exact modulo
whitespace: corpus and query are both whitespace-normalized (runs of whitespace collapse to
a single space) so line-wrapping and formatting never cause a false miss.

We use a pydivsufsort byte suffix array rather than infini-gram for this small interim
corpus: it is truly character-level and fully in-process, with no tokenizer boundary
effects. infini-gram (token-level) is the better tool once we scale to the full CSCS corpus.
"""

import json
import re
from pathlib import Path

import numpy as np
import pydivsufsort

SEP = b"\x00"  # document boundary; never appears in real text or model output
_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    return _WS.sub(" ", text).strip()


def build_index(texts, out_dir, meta=None):
    """Stream normalized texts into corpus.bin, then build and persist the suffix array.

    `texts` is any iterable of strings, so the caller can stream from disk and never hold the
    whole corpus in memory. Peak memory is the text plus its int32 suffix array."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    binp = out / "corpus.bin"

    n_docs = 0
    with binp.open("wb") as f:
        f.write(SEP)
        for t in texts:
            f.write(normalize(t).encode("utf-8", "ignore"))
            f.write(SEP)
            n_docs += 1

    arr = np.fromfile(binp, dtype=np.uint8)  # writable (sa_search/divsufsort reject readonly)
    sa = np.asarray(pydivsufsort.divsufsort(arr))
    np.save(out / "sa.npy", sa)

    info = {"n_docs": n_docs, "n_bytes": int(arr.shape[0]), "sa_dtype": str(sa.dtype)}
    if meta:
        info.update(meta)
    (out / "meta.json").write_text(json.dumps(info, indent=2))
    del arr, sa
    return info


class SAIndex:
    """Loads a prebuilt index (memmapped, low RAM) and answers substring queries."""

    def __init__(self, index_dir):
        d = Path(index_dir)
        # sa_search rejects readonly arrays, so open writable memmaps (we only ever read them)
        self._text = np.memmap(d / "corpus.bin", dtype=np.uint8, mode="r+")
        self._sa = np.load(d / "sa.npy", mmap_mode="r+")
        self.meta = json.loads((d / "meta.json").read_text())

    def contains(self, s: str) -> bool:
        pat = normalize(s).encode("utf-8", "ignore")
        return bool(pat) and pydivsufsort.sa_search(self._text, self._sa, pat)[0] > 0

    def contains_span(self, output: str, min_len: int = 50) -> bool:
        b = normalize(output).encode("utf-8", "ignore")
        if len(b) < min_len:
            return False
        # if any min_len-byte window of the output is in the corpus, the output reproduces a
        # verbatim span of at least that length.
        for i in range(len(b) - min_len + 1):
            if pydivsufsort.sa_search(self._text, self._sa, b[i:i + min_len])[0] > 0:
                return True
        return False
