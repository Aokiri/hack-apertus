"""JSONL index plus a per-record sidecar. No database: plain text stays greppable and
diff-able, which is what makes a run auditable. Raw per-sample outputs live only in the
sidecar so the index stays small.

Writing goes through pydantic, so a malformed record raises and nothing is written."""

import json
from pathlib import Path

from .record import Record


def _paths(records_dir):
    base = Path(records_dir)
    return base / "index.jsonl", base / "sidecar"


def write_record(data, samples, records_dir) -> Record:
    """Validate and persist one record. `data` may be a Record or a plain dict; a dict is
    validated here, so a malformed record raises before any file is touched. The sidecar
    is written first and the index line last, so an indexed record always has its raw
    outputs on disk."""
    record = data if isinstance(data, Record) else Record.model_validate(data)
    index, sidecar_dir = _paths(records_dir)
    index.parent.mkdir(parents=True, exist_ok=True)
    sidecar_dir.mkdir(parents=True, exist_ok=True)

    line = record.model_dump_json()  # re-validates on the way out
    (sidecar_dir / f"{record.id}.json").write_text(
        json.dumps({"id": record.id, "samples": samples}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    with index.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    return record


def read_records(records_dir) -> list[Record]:
    index, _ = _paths(records_dir)
    if not index.exists():
        return []
    out = []
    for line in index.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(Record.model_validate_json(line))
    return out


def read_record(record_id, records_dir):
    return next((r for r in read_records(records_dir) if r.id == record_id), None)
