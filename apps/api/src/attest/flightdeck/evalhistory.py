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
not per case, so a recorded run is a single appended line in review. Sealed
cases appear under their hashed id (the report redacts before it reaches here),
so committing this file leaks no holdout content.
"""

import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any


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

    @classmethod
    def from_report(
        cls,
        *,
        gate_run_id: str,
        payload: dict[str, Any],
        results: list[dict[str, Any]],
        git_sha: str | None,
        git_dirty: bool,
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
            cases={
                r["case_id"]: {
                    "status": r["status"],
                    "score": r["score"],
                    "band": r["band"],
                    "signal": r["signal"],
                    "provenance": r["provenance"],
                }
                for r in results
            },
        )

    def to_json(self) -> str:
        return json.dumps(self.__dict__, sort_keys=True, default=str)

    @classmethod
    def from_json(cls, line: str) -> "RunRecord":
        return cls(**json.loads(line))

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


def load_last(path: Path) -> RunRecord | None:
    if not path.is_file():
        return None
    lines = [ln for ln in path.read_text().splitlines() if ln.strip()]
    return RunRecord.from_json(lines[-1]) if lines else None


def load_all(path: Path) -> list[RunRecord]:
    if not path.is_file():
        return []
    return [RunRecord.from_json(ln) for ln in path.read_text().splitlines() if ln.strip()]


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
