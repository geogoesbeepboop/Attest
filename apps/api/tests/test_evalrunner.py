"""L0 tests for the eval runner itself: the two-band split behaves as the
doctrine demands — Band-1 misses block (exit 1), Band-2 misses report — and the
signal split excludes mechanics from the reported score WITHOUT excusing it from
the gate."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from attest.flightdeck.evalrunner import main

GOOD = """\
suite: t_guarantee
band: guarantee
signal: real
provenance: authored
no_corpus_reason: synthetic fixture, no underlying dataset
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
signal: real
provenance: authored
no_corpus_reason: synthetic fixture, no underlying dataset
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
signal: mechanics
provenance: authored
no_corpus_reason: synthetic fixture, no underlying dataset
dataset_version: "test.1"
cases:
  - id: j1
    kind: recorded_route
    question: q
    recorded_route: a
    expected_route: b
"""

MECHANICS_JUDGMENT_PERFECT = """\
suite: t_mechanics_judgment
band: judgment
signal: mechanics
provenance: authored
no_corpus_reason: synthetic fixture, no underlying dataset
dataset_version: "test.1"
cases:
  - id: j-tautology
    kind: recorded_route
    question: q
    recorded_route: same
    expected_route: same
"""

MECHANICS_GUARANTEE_BROKEN = """\
suite: t_mechanics_guarantee
band: guarantee
signal: mechanics
provenance: authored
no_corpus_reason: synthetic fixture, no underlying dataset
dataset_version: "test.1"
cases:
  - id: g-mech-broken
    kind: recorded_route
    question: q
    recorded_route: a
    expected_route: b
"""

RECORDED_WITHOUT_SOURCE = """\
suite: t_unsourced
band: guarantee
signal: real
provenance: recorded
dataset_version: "test.1"
corpus:
  snapshot_id: "unsnapshotted:test"
  fiscal_years: ["2024"]
  agencies: ["846"]
  scope: golden
cases:
  - id: g-unsourced
    kind: span_verify
    text: "x ⟦fact:a⟧5⟦/fact⟧"
    facts: { a: "5" }
    expect_verdicts: [verified]
"""

GOLDEN_IN_SEALED_YEAR = """\
suite: t_leaky_golden
band: guarantee
signal: real
provenance: authored
dataset_version: "test.1"
corpus:
  snapshot_id: "unsnapshotted:test"
  fiscal_years: ["2026"]
  agencies: ["999"]
  scope: golden
cases:
  - id: g-leak
    kind: span_verify
    text: "x ⟦fact:a⟧5⟦/fact⟧"
    facts: { a: "5" }
    expect_verdicts: [verified]
"""

UNKNOWN_KEY = """\
suite: t_typo
band: guarantee
signal: real
provenanse: authored
dataset_version: "test.1"
cases:
  - id: g-typo
    kind: span_verify
    text: "x"
    facts: {}
    expect_verdicts: []
"""


def make_manifest(suites: dict[str, str], min_guarantee: int, **extra: Any) -> str:
    doc: dict[str, Any] = {
        "expected_suites": {name: {"band": band} for name, band in suites.items()},
        "min_guarantee_cases": min_guarantee,
    }
    doc.update(extra)
    return yaml.safe_dump(doc)


def run(
    tmp_path: Path,
    *suites: str,
    manifest: str | None = None,
    holdouts: Path | None = None,
    argv_extra: list[str] | None = None,
) -> tuple[int, dict[str, Any]]:
    cases = tmp_path / "cases"
    cases.mkdir(exist_ok=True)
    names = {}
    for i, s in enumerate(suites):
        (cases / f"s{i}.yaml").write_text(s)
        doc = yaml.safe_load(s)
        names[doc["suite"]] = doc["band"]
    # Default floor counts only REAL guarantee suites, mirroring the runner.
    min_g = sum(
        len(yaml.safe_load(s)["cases"])
        for s in suites
        if yaml.safe_load(s)["band"] == "guarantee" and yaml.safe_load(s)["signal"] == "real"
    )
    (cases / "manifest.yaml").write_text(
        manifest if manifest is not None else make_manifest(names, min_g)
    )
    report = tmp_path / "report.json"
    if holdouts is None:
        holdouts = tmp_path / "holdouts"
        holdouts.mkdir(exist_ok=True)
    code = main(
        [
            "--cases", str(cases),
            "--holdouts", str(holdouts),
            "--report", str(report),
            "--manifest", str(cases / "manifest.yaml"),
            "--history", str(tmp_path / "history.jsonl"),
            "--delta", str(tmp_path / "delta.md"),
            *(argv_extra or []),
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
    assert report["bands"]["guarantee"]["real_passed"] == 1
    assert report["bands"]["guarantee"]["real_total"] == 2


def test_judgment_miss_reports_but_never_blocks(tmp_path: Path) -> None:
    code, _ = run(tmp_path, GOOD, JUDGMENT_MISS)
    assert code == 0


def test_planted_vacuous_guarantee_band_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: zero guarantee cases must NOT score a vacuous 100% —
    the manifest minimum turns silent shrinkage into a blocking failure."""
    code, report = run(
        tmp_path,
        JUDGMENT_MISS,
        manifest=make_manifest({"t_judgment": "judgment"}, min_guarantee=1),
    )
    assert code == 1
    assert report["bands"]["guarantee"]["real_total"] == 0
    assert report["bands"]["guarantee"]["pct"] is None


def test_planted_missing_expected_suite_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: a renamed/deleted suite file fails loudly."""
    code, _ = run(
        tmp_path,
        GOOD,
        manifest=make_manifest({"t_guarantee": "guarantee", "t_vanished": "guarantee"}, 1),
    )
    assert code == 1


def test_mechanics_judgment_never_reaches_the_headline(tmp_path: Path) -> None:
    """PLANTED FAILURE MODE: a tautological suite scoring a perfect 1.0 must NOT
    produce a reported mean. This is the exact shape of the fake `mean=1.000`
    that `routing_replay` printed before this round — a number true by
    construction is worse than no number."""
    code, report = run(tmp_path, GOOD, MECHANICS_JUDGMENT_PERFECT)
    assert code == 0
    assert report["bands"]["judgment"]["mean_score"] is None
    assert report["bands"]["judgment"]["real_total"] == 0
    assert report["bands"]["judgment"]["mechanics_total"] == 1
    assert report["bands"]["judgment"]["mechanics_passed"] == 1


def test_mechanics_guarantee_failure_still_blocks(tmp_path: Path) -> None:
    """Signal governs AGGREGATION, never gating. A mechanics fixture going red
    means the runner itself is broken, which must block even though its score is
    excluded from the reported percentage."""
    code, report = run(tmp_path, GOOD, MECHANICS_GUARANTEE_BROKEN)
    assert code == 1
    assert report["bands"]["guarantee"]["pct"] == 100.0  # real cases all pass...
    assert report["bands"]["guarantee"]["mechanics_passed"] == 0  # ...but this blocked


def test_planted_nonauthored_floor_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: the ratchet only ever goes up. A suite of purely authored
    cases cannot satisfy a non-authored floor."""
    code, _ = run(
        tmp_path,
        GOOD,
        manifest=make_manifest(
            {"t_guarantee": "guarantee"}, 1, min_nonauthored_guarantee_cases=1
        ),
    )
    assert code == 1


def test_planted_recorded_case_without_source_blocks(tmp_path: Path) -> None:
    """A case claiming to come from reality must say from where, or the claim is
    unfalsifiable."""
    code, _ = run(tmp_path, RECORDED_WITHOUT_SOURCE)
    assert code == 1


def test_planted_golden_case_in_sealed_year_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: straying a golden case into the held-out fiscal year is
    the one holdout leak an honest agent commits by accident, so it is enforced
    rather than merely documented."""
    code, _ = run(
        tmp_path,
        GOLDEN_IN_SEALED_YEAR,
        manifest=make_manifest(
            {"t_leaky_golden": "guarantee"},
            1,
            holdout_fiscal_years=["2026"],
            holdout_year_exceptions=[{"fy": "2026", "agencies": ["846", "056"]}],
        ),
    )
    assert code == 1


def test_planted_unknown_key_in_suite_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: `provenanse:` used to be silently ignored. extra=forbid
    turns a typo into a blocking validation problem instead of a quiet default."""
    code, _ = run(tmp_path, UNKNOWN_KEY)
    assert code == 1


def test_planted_missing_holdouts_dir_is_loud(tmp_path: Path) -> None:
    """PLANTED FAILURE: a missing holdouts DIRECTORY is a path bug, not the
    benign 'no key locally' skip. Conflating them meant a bad --holdouts path
    printed a reassuring 'expected outside CI' and scored green."""
    code, _ = run(tmp_path, GOOD, holdouts=tmp_path / "does-not-exist")
    assert code == 1


SIGNAL_INFLATED = """\
suite: t_inflated
band: judgment
signal: real
provenance: authored
no_corpus_reason: synthetic fixture, no underlying dataset
dataset_version: "test.1"
cases:
  - id: j-inflated
    kind: recorded_route
    question: q
    recorded_route: same
    expected_route: same
"""

GOLDEN_UNSCOPED_YEARS = """\
suite: t_unscoped
band: guarantee
signal: real
provenance: authored
dataset_version: "test.1"
corpus:
  snapshot_id: "unsnapshotted:test"
  agencies: ["999"]
  scope: golden
cases:
  - id: g-unscoped
    kind: span_verify
    text: "x ⟦fact:a⟧5⟦/fact⟧"
    facts: { a: "5" }
    expect_verdicts: [verified]
"""

NO_CORPUS_AT_ALL = """\
suite: t_silent
band: guarantee
signal: real
provenance: authored
dataset_version: "test.1"
cases:
  - id: g-silent
    kind: span_verify
    text: "x ⟦fact:a⟧5⟦/fact⟧"
    facts: { a: "5" }
    expect_verdicts: [verified]
"""

FAKE_SNAPSHOT_ID = """\
suite: t_fake_snapshot
band: guarantee
signal: real
provenance: authored
dataset_version: "test.1"
corpus:
  snapshot_id: "pinned-abcdef123456"
  fiscal_years: ["2024"]
  agencies: ["999"]
  scope: golden
cases:
  - id: g-fake
    kind: span_verify
    text: "x ⟦fact:a⟧5⟦/fact⟧"
    facts: { a: "5" }
    expect_verdicts: [verified]
"""


def test_planted_signal_inflation_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: signal is a property of the GRADER, not a claim a suite
    can make about itself. Declaring `real` over a tautological grader would
    resurrect the fabricated climbing mean this round exists to delete."""
    code, _ = run(tmp_path, GOOD, SIGNAL_INFLATED)
    assert code == 1


def test_planted_suite_with_no_corpus_and_no_reason_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: silently having no corpus was the holdout-year check's
    bypass — an agent hand-writing a case from sealed-year figures correctly
    labels it `authored`, which took the unchecked path."""
    code, _ = run(tmp_path, NO_CORPUS_AT_ALL)
    assert code == 1


def test_planted_corpus_without_fiscal_years_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: the year check only iterated declared years, so omitting
    the list skipped it entirely while still looking scoped."""
    code, _ = run(
        tmp_path,
        GOLDEN_UNSCOPED_YEARS,
        manifest=make_manifest({"t_unscoped": "guarantee"}, 1, holdout_fiscal_years=["2026"]),
    )
    assert code == 1


def test_planted_invented_snapshot_id_blocks(tmp_path: Path) -> None:
    """PLANTED FAILURE: `max_unsnapshotted_suites: 0` — the first acceptance line
    of the Phase-1a contract — must not be satisfiable by inventing a string that
    merely lacks the sentinel prefix."""
    code, _ = run(tmp_path, FAKE_SNAPSHOT_ID)
    assert code == 1


def test_red_run_is_never_recorded_as_a_gate(tmp_path: Path) -> None:
    """PLANTED FAILURE: a manifest problem leaves bands.guarantee.pct at 100.0,
    so a red run appended to history would be indistinguishable from a real gate
    forever after — and `gate` is what M=3 promotion counts."""
    history = tmp_path / "history.jsonl"
    code, report = run(
        tmp_path,
        GOOD,
        manifest=make_manifest({"t_guarantee": "guarantee", "t_vanished": "guarantee"}, 1),
        argv_extra=["--record", "--history", str(history)],
    )
    assert code == 1
    assert report["bands"]["guarantee"]["pct"] == 100.0  # the trap: still looks green
    assert not history.exists(), "a failing run must never become a promotion gate"


def test_green_run_is_recorded(tmp_path: Path) -> None:
    history = tmp_path / "history.jsonl"
    code, _ = run(tmp_path, GOOD, argv_extra=["--record", "--history", str(history)])
    assert code == 0
    assert len(history.read_text().strip().splitlines()) == 1


def test_evalrunner_module_entrypoint(tmp_path: Path) -> None:
    """REGRESSION: evals.sh runs `python -m attest.flightdeck.evalrunner`, which
    loads the runner twice — once as __main__, once when a grader imports it
    back. Enum members from the two copies are not identical, so `status is
    Status.PASS` silently returned False for every out-of-runner grader while
    the report still printed 'pass'. Calling main() in-process cannot reproduce
    it; only the real entrypoint can."""
    repo_api = Path(__file__).resolve().parents[1]
    proc = subprocess.run(
        [
            sys.executable, "-m", "attest.flightdeck",
            "--report", str(tmp_path / "report.json"),
            "--history", str(tmp_path / "history.jsonl"),
            "--delta", str(tmp_path / "delta.md"),
        ],
        cwd=repo_api,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    report = json.loads((tmp_path / "report.json").read_text())
    assert report["bands"]["guarantee"]["pct"] == 100.0
    assert all(c["passed"] == (c["status"] == "pass") for c in report["cases"])
