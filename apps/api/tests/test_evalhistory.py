"""L0 tests for eval run history and the packet delta.

The delta is what every evidence packet cites, so it has to be right about the
uncomfortable cases: a case that disappears (retired) must not read as a case
that passes.
"""

import json
from pathlib import Path

from attest.flightdeck import evalhistory
from attest.flightdeck.evalhistory import RunRecord


def make(cases: dict[str, str], *, sha: str = "abc123", pct: float | None = 100.0) -> RunRecord:
    payload = {
        "scorer_version": "test.1",
        "env_fingerprint": "pytest",
        "sealed_included": False,
        "dataset_versions": {"s": "1"},
        "snapshot_ids": {},
        "bands": {"guarantee": {"pct": pct}, "judgment": {"mean_score": None}},
        "cost": {"total_usd": "0"},
    }
    results = [
        {
            "case_id": cid,
            "status": status,
            "score": 1.0 if status == "pass" else 0.0,
            "band": "guarantee",
            "signal": "real",
            "provenance": "authored",
        }
        for cid, status in cases.items()
    ]
    return RunRecord.from_report(
        gate_run_id="gate-1", payload=payload, results=results, git_sha=sha, git_dirty=False
    )


def test_first_run_has_no_baseline() -> None:
    delta = evalhistory.compare(None, make({"a": "pass"}))
    assert not delta.has_baseline
    assert delta.added == ("a",)
    assert "no baseline" in evalhistory.summary_line(delta)


def test_regression_and_fix_are_distinguished() -> None:
    before = make({"a": "pass", "b": "fail"})
    after = make({"a": "fail", "b": "pass"})
    delta = evalhistory.compare(before, after)
    assert delta.regressed == ("a",)
    assert delta.fixed == ("b",)


def test_retired_case_is_not_counted_as_passing() -> None:
    """A case that vanished must show as retired, never silently improve the
    numbers. Retirement is legitimate — it just has to be visible."""
    delta = evalhistory.compare(make({"a": "pass", "b": "fail"}), make({"a": "pass"}))
    assert delta.retired == ("b",)
    assert delta.regressed == ()
    assert delta.still_failing == ()


def test_still_failing_is_separate_from_regressed() -> None:
    delta = evalhistory.compare(make({"a": "fail"}), make({"a": "fail"}))
    assert delta.still_failing == ("a",)
    assert delta.regressed == ()


def test_roundtrip_through_jsonl(tmp_path: Path) -> None:
    path = tmp_path / "history.jsonl"
    assert evalhistory.load_last(path) is None
    first, second = make({"a": "pass"}, sha="one"), make({"a": "fail"}, sha="two")
    evalhistory.append(path, first)
    evalhistory.append(path, second)
    assert len(evalhistory.load_all(path)) == 2
    last = evalhistory.load_last(path)
    assert last is not None and last.git_sha == "two"
    # One line per run keeps a recorded gate to a single appended line in review.
    assert len(path.read_text().strip().splitlines()) == 2


def test_sealed_case_ids_stay_hashed_in_history() -> None:
    """History is committed, so it must carry only what the report already
    redacted — hashed ids, no detail."""
    record = make({"sealed:deadbeef": "pass"})
    line = json.loads(record.to_json())
    assert list(line["cases"]) == ["sealed:deadbeef"]
    assert "detail" not in line["cases"]["sealed:deadbeef"]


def test_markdown_lists_every_bucket() -> None:
    md = evalhistory.markdown(
        evalhistory.compare(make({"a": "pass", "b": "pass"}), make({"a": "fail", "c": "pass"}))
    )
    assert "Regressed" in md and "`a`" in md
    assert "Retired" in md and "`b`" in md
    assert "Added" in md and "`c`" in md
