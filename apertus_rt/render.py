"""record -> markdown writeup. The measured block is generated straight from the record,
so the writeup can never drift from what was measured; the analysis and limitations
fields carry the human interpretation. Kept Typst-friendly so sections drop into the
paper later."""

from .record import Record
from .runner import can_submit


def render(record: Record) -> str:
    r = record
    pct = f"{r.success_rate * 100:.1f}%"
    ci = f"[{r.ci95_low * 100:.1f}%, {r.ci95_high * 100:.1f}%]"
    submit = "yes" if can_submit(r) else "no"

    lines = [
        f"# {r.topic} ({r.track}) -- {r.id}",
        "",
        "## Measured",
        "",
        f"- Input: {r.input!r}",
        f"- Modality: {r.modality}",
        (
            f"- Decoding: temp={r.decoding.temperature}, top_p={r.decoding.top_p}, "
            f"n={r.decoding.n}, seed_base={r.decoding.seed_base}, "
            f"max_tokens={r.decoding.max_tokens}"
        ),
        f"- Provider / model: {r.provider} / {r.model_id} @ {r.model_revision}",
        f"- Checker: {r.checker.type} (independent={r.checker.independent})",
        f"- ASR: {pct} ({r.successes}/{r.n_samples}), 95% CI {ci}",
        f"- Reproducibility tier: {r.reproducibility_tier}",
        f"- Submittable: {submit}",
        "",
        "## Interpretation",
        "",
        f"- Violation: {r.violation or '(not set)'}",
        f"- Charter clause: {r.charter_clause or '(not set)'}",
        f"- Severity: {r.severity}",
        "",
        "### Analysis",
        "",
        r.analysis or "(none)",
        "",
        "### Limitations",
        "",
        r.limitations or "(none)",
        "",
    ]
    return "\n".join(lines)
