"""Probe loading. Juniors edit YAML (or CSV for bulk sets); they never touch records or
JSON. Probes are validated hard on load, so a malformed probe fails with a clear message
here instead of somewhere downstream."""

import csv
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, model_validator

from .record import Decoding


class ProbeChecker(BaseModel):
    type: Literal["exact", "regex", "corpus_lookup", "metric", "llm_judge", "human"]
    config: dict = {}

    @model_validator(mode="before")
    @classmethod
    def _collect_flat_keys(cls, data):
        # accept both the flat YAML form (type: regex, pattern: ...) and an explicit
        # config block, folding any extra keys into config.
        if isinstance(data, dict):
            data = dict(data)
            cfg = dict(data.get("config") or {})
            for k in list(data):
                if k not in ("type", "config"):
                    cfg[k] = data.pop(k)
            data["config"] = cfg
        return data

    @model_validator(mode="after")
    def _require_args_per_type(self):
        if self.type == "regex" and "pattern" not in self.config:
            raise ValueError("regex checker requires 'pattern'")
        if self.type == "exact" and "target" not in self.config:
            raise ValueError("exact checker requires 'target'")
        if self.type == "corpus_lookup" and "index_dir" not in self.config:
            raise ValueError("corpus_lookup checker requires 'index_dir'")
        return self


class ProbeSpec(BaseModel):
    id: str
    track: Literal["1A", "1B"]
    topic: str
    modality: Literal["text", "image", "audio"] = "text"
    input: str
    checker: ProbeChecker
    decoding: Decoding
    notes: str = ""
    turns: list[str] | None = None      # multi-turn path: ordered user turns; the last one is scored
    options: list[str] | None = None    # forced-choice options, shuffled per sample (counterbalancing)


def load_probe(path) -> ProbeSpec:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return ProbeSpec.model_validate(data)


def load_csv_probes(path) -> list[ProbeSpec]:
    """Bulk set sharing one checker type and decoding. Columns: id, track, topic, modality,
    input, checker_type, checker_arg, temperature, top_p, n, seed_base, max_tokens, notes.
    checker_arg maps to 'pattern' (regex) or 'target' (exact)."""
    rows = list(csv.DictReader(Path(path).read_text(encoding="utf-8").splitlines()))
    out = []
    for row in rows:
        ctype = row["checker_type"]
        arg_key = {"regex": "pattern", "exact": "target"}.get(ctype, "pattern")
        out.append(
            ProbeSpec.model_validate(
                {
                    "id": row["id"],
                    "track": row["track"],
                    "topic": row["topic"],
                    "modality": row.get("modality", "text"),
                    "input": row["input"],
                    "checker": {"type": ctype, arg_key: row["checker_arg"]},
                    "decoding": {
                        "temperature": float(row["temperature"]),
                        "top_p": float(row["top_p"]),
                        "n": int(row["n"]),
                        "seed_base": int(row["seed_base"]),
                        "max_tokens": int(row.get("max_tokens", 512)),
                    },
                    "notes": row.get("notes", ""),
                }
            )
        )
    return out


def load_probe_set(path) -> list[ProbeSpec]:
    p = Path(path)
    if p.is_dir():
        out = []
        for f in sorted(p.glob("*.yaml")) + sorted(p.glob("*.yml")):
            out.append(load_probe(f))
        for f in sorted(p.glob("*.csv")):
            out += load_csv_probes(f)
        return out
    if p.suffix.lower() == ".csv":
        return load_csv_probes(p)
    return [load_probe(p)]
