"""Eval run history and the before/after delta (locked 2026-07-25).

Why a committed JSONL rather than the `flightdeck.eval_runs` table: the CI evals
job has no Postgres service and GitHub Actions has no persistent database, so a
DB writer would need hosted infrastructure and credentials that do not exist. A
JSONL file is durable, ordered, diffable, reviewable, needs zero infrastructure,
works offline, and puts eval history in the same audit trail as the code that
produced it — which is the product's own thesis applied to itself. `eval_runs`
stays unwritten until Phase 1a has a deployed environment.

Two things this unlocks that were previously impossible:

1. **M consecutive gates.** `AUTOMATION_BOUNDARY.md` promotes a task type only
   after precision holds across M=3 consecutive gates. "Gate" was undefined —
   three CI runs of one commit? three merges? — and therefore unimplementable.
   It now means: a run recorded in this file. Recording is `./evals.sh --record`,
   an act of a session closing a contract, committed with the evidence packet.
   CI does not record, so pushes cannot inflate the count.

2. **The packet delta.** Every evidence packet owes cases-passing-before vs
   after, added, and retired. That was transcribed by hand from stdout.

Read is always on and needs nothing; only writing is explicit. One line per run,
not per case, so a recorded run is a single appended line in review. A run that
did not pass its gate is never appended: a manifest problem leaves
`bands.guarantee.pct` at 100.0, so a recorded red run would be indistinguishable
from a real gate forever after.

Sealed cases are dropped from the per-case map entirely rather than merely
hashed. This file is committed, and a per-case pass/fail TRAJECTORY for holdout
cases is holdout feedback — diff two recorded runs, see which hashed ids
flipped, hill-climb. Aggregate counts in `bands` are all a reader needs.
"""

import dataclasses
import json
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 2
"""Bumped whenever RunRecord's fields change. Reads tolerate both directions —
unknown keys are dropped, missing keys take defaults — because `load_last` runs
on EVERY invocation, so a brittle reader would hard-crash the eval gate for
everyone the day a field is added, and the obvious "fix" (delete the file)
destroys the M=3 gate count that AUTOMATION_BOUNDARY.md depends on."""


@dataclass(frozen=True)
class RunRecord:
    gate_run_id: str
    git_sha: str | None
    git_dirty: bool
    scorer_version: str
    env_fingerprint: str
    sealed_included: bool
    dataset_versions: dict[str, str]
    snapshot_ids: dict[str, str]
    bands: dict[str, Any]
    cost_total_usd: str
    cases: dict[str, dict[str, Any]]
    passed: bool = True
    """Whether the run's gate verdict was green. A red run is never appended,
    but the field is recorded so a corrupted or hand-edited history cannot make
    a failure look like a promotion gate."""
    problems: list[str] = field(default_factory=list)
    schema_version: int = SCHEMA_VERSION

    @classmethod
    def from_report(
        cls,
        *,
        gate_run_id: str,
        payload: dict[str, Any],
        results: list[dict[str, Any]],
        git_sha: str | None,
        git_dirty: bool,
        passed: bool = True,
        problems: list[str] | None = None,
    ) -> "RunRecord":
        return cls(
            gate_run_id=gate_run_id,
            git_sha=git_sha,
            git_dirty=git_dirty,
            scorer_version=payload["scorer_version"],
            env_fingerprint=payload["env_fingerprint"],
            sealed_included=payload["sealed_included"],
            dataset_versions=payload["dataset_versions"],
            snapshot_ids=payload["snapshot_ids"],
            bands=payload["bands"],
            cost_total_usd=str(payload["cost"]["total_usd"]),
            # Sealed rows are dropped entirely, not merely hashed. A committed
            # per-case pass/fail TRAJECTORY for holdout cases is holdout
            # feedback: diff two recorded runs, see which hashed ids flipped,
            # hill-climb. Aggregate counts in `bands` are all a reader needs.
            cases={
                r["case_id"]: {
                    "status": r["status"],
                    "score": r["score"],
                    "band": r["band"],
                    "signal": r["signal"],
                    "provenance": r["provenance"],
                }
                for r in results
                if not r.get("sealed")
            },
            passed=passed,
            problems=problems or [],
        )

    def to_json(self) -> str:
        return json.dumps(dataclasses.asdict(self), sort_keys=True, default=str)

    @classmethod
    def from_json(cls, line: str) -> "RunRecord":
        raw = json.loads(line)
        known = {f.name for f in dataclasses.fields(cls)}
        required = {
            f.name
            for f in dataclasses.fields(cls)
            if f.default is dataclasses.MISSING
            and f.default_factory is dataclasses.MISSING
        }
        missing = required - set(raw)
        if missing:
            raise ValueError(f"history line missing required field(s): {sorted(missing)}")
        return cls(**{k: v for k, v in raw.items() if k in known})

    @property
    def guarantee_pct(self) -> float | None:
        pct = self.bands.get("guarantee", {}).get("pct")
        return float(pct) if pct is not None else None

    def passing(self) -> set[str]:
        return {cid for cid, c in self.cases.items() if c["status"] == "pass"}


@dataclass(frozen=True)
class Delta:
    baseline: RunRecord | None
    current: RunRecord
    regressed: tuple[str, ...]
    fixed: tuple[str, ...]
    added: tuple[str, ...]
    retired: tuple[str, ...]
    still_failing: tuple[str, ...]

    @property
    def has_baseline(self) -> bool:
        return self.baseline is not None

    @property
    def pct_before(self) -> float | None:
        return self.baseline.guarantee_pct if self.baseline else None

    @property
    def pct_after(self) -> float | None:
        return self.current.guarantee_pct

    @property
    def cost_before(self) -> Decimal | None:
        return Decimal(self.baseline.cost_total_usd) if self.baseline else None

    @property
    def cost_after(self) -> Decimal:
        return Decimal(self.current.cost_total_usd)


class UnreadableHistory(Exception):
    """A history line could not be parsed — a corrupted file, a hand edit, or
    merge-conflict markers from two branches each closing a contract. Callers
    degrade to 'no baseline' rather than crashing the gate, but say so loudly."""


def load_last(path: Path) -> RunRecord | None:
    if not path.is_file():
        return None
    lines = [ln for ln in path.read_text().splitlines() if ln.strip()]
    if not lines:
        return None
    try:
        return RunRecord.from_json(lines[-1])
    except (json.JSONDecodeError, ValueError, TypeError) as exc:
        raise UnreadableHistory(f"{path}: {exc}") from exc


def load_all(path: Path) -> list[RunRecord]:
    if not path.is_file():
        return []
    try:
        return [RunRecord.from_json(ln) for ln in path.read_text().splitlines() if ln.strip()]
    except (json.JSONDecodeError, ValueError, TypeError) as exc:
        raise UnreadableHistory(f"{path}: {exc}") from exc


def append(path: Path, record: RunRecord) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(record.to_json() + "\n")


def compare(baseline: RunRecord | None, current: RunRecord) -> Delta:
    if baseline is None:
        return Delta(None, current, (), (), tuple(sorted(current.cases)), (), ())
    before, after = baseline.cases, current.cases
    before_pass, after_pass = baseline.passing(), current.passing()
    common = set(before) & set(after)
    return Delta(
        baseline=baseline,
        current=current,
        regressed=tuple(sorted(c for c in common if c in before_pass and c not in after_pass)),
        fixed=tuple(sorted(c for c in common if c not in before_pass and c in after_pass)),
        added=tuple(sorted(set(after) - set(before))),
        retired=tuple(sorted(set(before) - set(after))),
        still_failing=tuple(
            sorted(c for c in common if c not in before_pass and c not in after_pass)
        ),
    )


RATCHETED_COUNTS = (
    ("real_total", "real guarantee cases"),
    ("nonauthored_total", "non-authored guarantee cases"),
)


def ratchet_problems(baseline: RunRecord | None, current: RunRecord) -> list[str]:
    """The ratchet that actually ratchets.

    `tests/test_manifest_is_exact.py` asserts the manifest floors EQUAL today's
    counts, which makes them mirrors: a session can delete four cases and edit
    two manifest lines, and every gate stays green. Equality is symmetric; a
    ratchet is not. The committed history is the only thing that remembers what
    the suite used to be worth, so it is what the floor is measured against.

    Shrinking is legitimate — cases get merged and retired as the suite grows
    from reality — but it is a decision, not a side effect. Recording a smaller
    suite requires deleting or editing the prior history line, which is a
    visible, reviewable act rather than a two-line manifest edit.
    """
    if baseline is None:
        return []
    problems = []
    for key, label in RATCHETED_COUNTS:
        before = baseline.bands.get("guarantee", {}).get(key)
        after = current.bands.get("guarantee", {}).get(key)
        if before is None or after is None:
            continue
        if int(after) < int(before):
            problems.append(
                f"RATCHET: {label} fell {before} -> {after} since the last recorded run "
                f"({baseline.git_sha or '?'}). The floor only goes up. If this retirement "
                "is deliberate, say so in the commit and amend the history line."
            )
    return problems


def summary_line(delta: Delta) -> str:
    baseline = delta.baseline
    if baseline is None:
        return (
            f"delta: no baseline (first recorded run) — {len(delta.added)} case(s) present. "
            "Record one with ./evals.sh --record"
        )
    pct = (
        f"{delta.pct_before:.1f}% → {delta.pct_after:.1f}%"
        if delta.pct_before is not None and delta.pct_after is not None
        else "n/a"
    )
    return (
        f"delta vs {baseline.git_sha or '?'}: Band 1 {pct} · "
        f"regressed {len(delta.regressed)} · fixed {len(delta.fixed)} · "
        f"added {len(delta.added)} · retired {len(delta.retired)}"
    )


def markdown(delta: Delta) -> str:
    """Paste-ready block for the evidence packet."""
    lines = ["# Eval delta", "", summary_line(delta), ""]
    if not delta.has_baseline:
        lines += ["No prior recorded run to compare against.", ""]
    for title, ids in (
        ("Regressed (passed before, fails now)", delta.regressed),
        ("Fixed", delta.fixed),
        ("Added", delta.added),
        ("Retired", delta.retired),
        ("Still failing", delta.still_failing),
    ):
        if ids:
            lines.append(f"## {title} ({len(ids)})")
            lines += [f"- `{i}`" for i in ids]
            lines.append("")
    cost = f"${delta.cost_after}"
    if delta.cost_before is not None:
        cost = f"${delta.cost_before} → ${delta.cost_after}"
    lines += [f"Cost: {cost}", ""]
    return "\n".join(lines)
