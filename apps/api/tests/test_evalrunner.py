"""L0 tests for the eval runner itself: the two-band split behaves as the
doctrine demands — Band-1 misses block (exit 1), Band-2 misses report."""

import json
from pathlib import Path
from typing import Any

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


def make_manifest(suites: dict[str, str], min_guarantee: int) -> str:
    lines = ["expected_suites:"]
    lines += [f"  {name}: {band}" for name, band in suites.items()]
    lines.append(f"min_guarantee_cases: {min_guarantee}")
    return "\n".join(lines) + "\n"


def run(tmp_path: Path, *suites: str, manifest: str | None = None) -> tuple[int, dict[str, Any]]:
    cases = tmp_path / "cases"
    cases.mkdir()
    names = {}
    for i, s in enumerate(suites):
        (cases / f"s{i}.yaml").write_text(s)
        doc_suite = [ln for ln in s.splitlines() if ln.startswith("suite:")][0].split()[1]
        doc_band = [ln for ln in s.splitlines() if ln.startswith("band:")][0].split()[1]
        names[doc_suite] = doc_band
    min_g = sum(1 for b in names.values() if b == "guarantee")
    (cases / "manifest.yaml").write_text(
        manifest if manifest is not None else make_manifest(names, min_g)
    )
    report = tmp_path / "report.json"
    holdouts = tmp_path / "no-holdouts"
    code = main(
        [
            "--cases", str(cases),
            "--holdouts", str(holdouts),
            "--report", str(report),
            "--manifest", str(cases / "manifest.yaml"),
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


def test_planted_vacuous_guarantee_band_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: zero guarantee cases must NOT score a vacuous 100% —
    the manifest minimum turns silent shrinkage into a blocking failure."""
    code, report = run(
        tmp_path,
        JUDGMENT_MISS,
        manifest=make_manifest({"t_judgment": "judgment"}, min_guarantee=1),
    )
    assert code == 1
    assert report["bands"]["guarantee"]["total"] == 0


def test_planted_missing_expected_suite_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: a renamed/deleted suite file fails loudly."""
    code, _ = run(
        tmp_path,
        GOOD,
        manifest=make_manifest({"t_guarantee": "guarantee", "t_vanished": "guarantee"}, 1),
    )
    assert code == 1
