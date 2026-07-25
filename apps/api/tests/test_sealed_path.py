"""The sealed band is the ONE band that only ever executes in CI, which makes it
the one band a local `./evals.sh` green cannot vouch for.

That gap already bit once: this round made `signal` and `provenance` required
under `extra="forbid"`, and the committed holdout had been sealed under the
earlier schema. Locally everything was green — the sealed path never ran — while
CI, which holds the decrypt key, would have hit a validation failure on a file
no session is permitted to open and fix.

These tests exercise the full sealed path against an EPHEMERAL identity
generated here, sealing a synthetic suite to a tmp_path. They never read,
decrypt, or reference anything under `holdouts/` — that is a binding repo
invariant (CLAUDE.md) and the point of the seal.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from pyrage import encrypt as age_encrypt
from pyrage import x25519

from attest.flightdeck.evalrunner import main

SEALED_SUITE = """\
suite: t_sealed
band: guarantee
signal: real
provenance: sampled
dataset_version: "test.1"
corpus:
  snapshot_id: "unsnapshotted:test"
  fiscal_years: ["2026"]
  agencies: ["999"]
  scope: holdout
cases:
  - id: sealed-1
    kind: span_verify
    text: "x ⟦fact:a⟧5⟦/fact⟧"
    facts: { a: "5" }
    expect_verdicts: [verified]
    source:
      origin: synthetic
      captured_at: "2026-07-25"
"""

LEGACY_SCHEMA_SUITE = """\
suite: t_sealed_legacy
band: guarantee
dataset_version: "test.1"
cases:
  - id: sealed-legacy-1
    kind: span_verify
    text: "x ⟦fact:a⟧5⟦/fact⟧"
    facts: { a: "5" }
    expect_verdicts: [verified]
"""

PLAIN_GOOD = """\
suite: t_guarantee
band: guarantee
signal: real
provenance: authored
no_corpus_reason: tests the verifier, not data
dataset_version: "test.1"
cases:
  - id: g1
    kind: span_verify
    text: "x ⟦fact:a⟧5⟦/fact⟧"
    facts: { a: "5" }
    expect_verdicts: [verified]
"""

MANIFEST = """\
expected_suites:
  t_guarantee: {band: guarantee, signal: real}
min_guarantee_cases: 1
min_sealed_guarantee_cases: 1
"""


def seal(tmp_path: Path, plaintext: str) -> tuple[Path, str]:
    """Seal to a throwaway identity created for this test only."""
    identity = x25519.Identity.generate()
    holdouts = tmp_path / "holdouts"
    holdouts.mkdir(exist_ok=True)
    (holdouts / "suite.age").write_bytes(
        age_encrypt(plaintext.encode(), [identity.to_public()])
    )
    return holdouts, str(identity)


def run_sealed(
    tmp_path: Path, sealed_plaintext: str, monkeypatch: pytest.MonkeyPatch
) -> tuple[int, dict[str, Any]]:
    cases = tmp_path / "cases"
    cases.mkdir(exist_ok=True)
    (cases / "plain.yaml").write_text(PLAIN_GOOD)
    (cases / "manifest.yaml").write_text(MANIFEST)
    holdouts, key = seal(tmp_path, sealed_plaintext)
    monkeypatch.setenv("ATTEST_TEST_HOLDOUT_KEY", key)
    report = tmp_path / "report.json"
    code = main(
        [
            "--cases", str(cases),
            "--holdouts", str(holdouts),
            "--key-env", "ATTEST_TEST_HOLDOUT_KEY",
            "--report", str(report),
            "--manifest", str(cases / "manifest.yaml"),
            "--history", str(tmp_path / "history.jsonl"),
            "--delta", str(tmp_path / "delta.md"),
        ]
    )
    return code, json.loads(report.read_text())


def test_sealed_suite_on_current_schema_runs_and_scores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, report = run_sealed(tmp_path, SEALED_SUITE, monkeypatch)
    assert code == 0, report
    assert report["sealed_included"] is True
    sealed_rows = [c for c in report["cases"] if c["sealed"]]
    assert len(sealed_rows) == 1
    # Redaction still holds on the sealed path: hashed id, no detail.
    assert sealed_rows[0]["case_id"].startswith("sealed:")
    assert sealed_rows[0]["detail"] == ""


def test_sealed_suite_on_legacy_schema_fails_loudly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REGRESSION: the exact break this round shipped. A sealed file predating a
    schema change must fail loudly with a message that names the fix — it must
    never be silently skipped, and it must not be papered over with defaults,
    because a holdout that quietly parses under assumed values is not a
    holdout."""
    code, report = run_sealed(tmp_path, LEGACY_SCHEMA_SUITE, monkeypatch)
    assert code == 1
    # The band ran (sealed_included is true) but contributed nothing — precisely
    # the shape CI's "holdout not silently absent" check cannot catch on its own.
    assert report["sealed_included"] is True
    assert not [c for c in report["cases"] if c["sealed"]]


def test_sealed_suite_may_not_declare_golden_scope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    golden = SEALED_SUITE.replace("scope: holdout", "scope: golden")
    code, _ = run_sealed(tmp_path, golden, monkeypatch)
    assert code == 1


def test_sealed_case_is_absent_from_committed_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """History is committed. A per-case pass/fail TRAJECTORY for holdout cases is
    holdout feedback — diff two runs, see which hashed ids flipped, hill-climb.
    Aggregate counts are all a reader needs."""
    from attest.flightdeck import evalhistory

    run_sealed(tmp_path, SEALED_SUITE, monkeypatch)
    cases = tmp_path / "cases"
    holdouts, key = seal(tmp_path, SEALED_SUITE)
    monkeypatch.setenv("ATTEST_TEST_HOLDOUT_KEY", key)
    main(
        [
            "--cases", str(cases),
            "--holdouts", str(holdouts),
            "--key-env", "ATTEST_TEST_HOLDOUT_KEY",
            "--report", str(tmp_path / "report.json"),
            "--manifest", str(cases / "manifest.yaml"),
            "--history", str(tmp_path / "history.jsonl"),
            "--delta", str(tmp_path / "delta.md"),
            "--record",
        ]
    )
    record = evalhistory.load_last(tmp_path / "history.jsonl")
    assert record is not None
    assert record.sealed_included is True
    assert not [cid for cid in record.cases if cid.startswith("sealed:")]
