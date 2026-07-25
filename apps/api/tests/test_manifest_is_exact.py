"""The ratchet, enforced against the REAL manifest and the REAL cases dir.

`min_guarantee_cases` as a `>=` floor catches a truncated load at runtime, but
it cannot catch silent shrinkage: with a floor of 5 and six cases present,
deleting a case leaves the gate green. These tests assert the floor equals the
actual count, so adding or retiring a case forces a manifest edit in the same
diff — which the manifest header already demanded and nothing enforced.

That is deliberate friction. Do not "fix" it by loosening the assertion.
"""

from pathlib import Path
from typing import Any

import yaml

from attest.flightdeck.evalschema import BaseCase, Provenance, Signal, SuiteDoc

CASES_DIR = Path(__file__).resolve().parents[1] / "evals" / "cases"
MANIFEST = CASES_DIR / "manifest.yaml"


def _suites() -> list[SuiteDoc]:
    return [
        SuiteDoc.model_validate(yaml.safe_load(p.read_text()))
        for p in sorted(CASES_DIR.glob("*.yaml"))
        if p.name != "manifest.yaml"
    ]


def _manifest() -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load(MANIFEST.read_text())
    return loaded


def _real_guarantee_cases() -> list[tuple[SuiteDoc, BaseCase]]:
    return [
        (doc, case)
        for doc in _suites()
        if doc.band == "guarantee" and doc.signal is Signal.REAL
        for case in doc.cases
    ]


def test_min_guarantee_cases_is_exact() -> None:
    assert int(_manifest()["min_guarantee_cases"]) == len(_real_guarantee_cases()), (
        "min_guarantee_cases must equal the actual real guarantee-case count — "
        "adding or retiring a case is a two-file diff by design"
    )


def test_min_nonauthored_guarantee_cases_is_exact() -> None:
    actual = sum(
        1
        for doc, case in _real_guarantee_cases()
        if doc.case_provenance(case) is not Provenance.AUTHORED
    )
    assert int(_manifest()["min_nonauthored_guarantee_cases"]) == actual, (
        "the non-authored ratchet must equal the actual count — it only ever goes up"
    )


def test_every_expected_suite_exists_and_matches() -> None:
    by_name = {doc.suite: doc for doc in _suites()}
    for name, spec in _manifest()["expected_suites"].items():
        assert name in by_name, f"manifest expects suite {name!r} but no case file declares it"
        assert by_name[name].band == spec["band"]
        assert by_name[name].signal.value == spec["signal"]


def test_no_suite_is_missing_from_the_manifest() -> None:
    """The reverse direction: a new case file must be registered, or it could
    land in the corpus without any floor covering it."""
    assert {doc.suite for doc in _suites()} == set(_manifest()["expected_suites"])


def test_unsnapshotted_ceiling_is_exact() -> None:
    """This one ratchets DOWN: it must equal today's count so Phase 1a cannot
    add an unpinned suite without editing the manifest."""
    actual = sum(1 for doc in _suites() if doc.corpus is not None and doc.corpus.unsnapshotted)
    assert int(_manifest()["max_unsnapshotted_suites"]) == actual
