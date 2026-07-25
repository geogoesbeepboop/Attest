"""L0 tests for the eval runner itself: the two-band split behaves as the
doctrine demands — Band-1 misses block (exit 1), Band-2 misses report."""

import json
from pathlib import Path

from attest.flightdeck.evalrunner import main

GOOD = """\
suite: t_guarantee
band: guarantee
dataset_version: "test.1"
cases:
  - id: g1
    kind: span_verify
    text: "x ⟦fact:a⟧5⟦/fact⟧"
    facts: { a: "5" }
    expect_verdicts: [verified]
"""

PLANTED_BAND1_MISS = """\
suite: t_guarantee_broken
band: guarantee
dataset_version: "test.1"
cases:
  - id: g-broken
    kind: span_verify
    text: "x ⟦fact:a⟧5⟦/fact⟧"
    facts: { a: "5" }
    expect_verdicts: [value_mismatch]  # wrong on purpose: verifier says verified
"""

JUDGMENT_MISS = """\
suite: t_judgment
band: judgment
dataset_version: "test.1"
cases:
  - id: j1
    kind: recorded_route
    question: q
    recorded_route: a
    expected_route: b
"""


def run(tmp_path: Path, *suites: str) -> tuple[int, dict]:
    cases = tmp_path / "cases"
    cases.mkdir()
    for i, s in enumerate(suites):
        (cases / f"s{i}.yaml").write_text(s)
    report = tmp_path / "report.json"
    holdouts = tmp_path / "no-holdouts"
    code = main(
        [
            "--cases", str(cases),
            "--holdouts", str(holdouts),
            "--report", str(report),
        ]
    )
    return code, json.loads(report.read_text())


def test_all_green_exits_zero(tmp_path: Path) -> None:
    code, report = run(tmp_path, GOOD)
    assert code == 0
    assert report["bands"]["guarantee"]["pct"] == 100.0
    assert report["sealed_included"] is False


def test_planted_band1_miss_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: a guarantee-band miss must exit nonzero — Band 1
    regressions block merge, that is the doctrine."""
    code, report = run(tmp_path, GOOD, PLANTED_BAND1_MISS)
    assert code == 1
    assert report["bands"]["guarantee"]["passed"] == 1
    assert report["bands"]["guarantee"]["total"] == 2


def test_judgment_miss_reports_but_never_blocks(tmp_path: Path) -> None:
    code, report = run(tmp_path, GOOD, JUDGMENT_MISS)
    assert code == 0
    assert report["bands"]["judgment"]["mean_score"] == 0.0
