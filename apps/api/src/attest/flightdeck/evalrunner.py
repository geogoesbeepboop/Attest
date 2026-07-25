"""Flightdeck's pytest-independent eval runner (decision #13: custom, two-band).

Band semantics (IDEATION §0, two-band doctrine):
- guarantee — saturating, verifier-owned. Anything below 100% FAILS the gate
  (exit 1). "Same score, N× cheaper" is the expected model-upgrade result here.
- judgment — climbing metrics. Reported as scores/trends; never blocks in the
  skeleton (drift quarantine arrives with live agents).

SIGNAL (locked 2026-07-25). Aggregated band scores count `signal: real` cases
only. A suite whose grader compares two constants authored in the same file is
`signal: mechanics`: it proves the runner works, and reporting it as a score
would mean printing a number that was true by construction. Band 2 honestly
reads `mean=n/a` when no real judgment cases exist, which is the current state
of the world. Note carefully: signal governs AGGREGATION ONLY. Every case,
mechanics included, still blocks Band 1 on failure — a mechanics fixture going
red means the runner itself is broken, which must block hardest of all.

Case files are typed (see evalschema.py) and versioned; sealed holdouts are the
same schema encrypted with age (via pyrage) under holdouts/ — decryptable only
where the key env var exists (CI). Locally the runner prints "holdout sealed —
skipped": sealed absence is loud, never silently green. A missing holdouts
DIRECTORY is a different thing entirely and is a blocking problem, not a
reassuring skip.

Skeleton scope: graders are deterministic (span_verify exercises the real span
verifier; coverage_definition exercises core.coverage against recorded Phase-0
rows). Per-case cost is reported and totalled from day one so "cost per accepted
case" — a headline KPI — is never retrofitted onto a suite that grew without it.
"""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from attest.core.spans import verify_spans
from attest.flightdeck import evalhistory
from attest.flightdeck.coveragegrader import grade_coverage_definition
from attest.flightdeck.evalschema import (
    AnyCase,
    Grade,
    GradeContext,
    Provenance,
    RecordedRouteCase,
    Signal,
    SpanVerifyCase,
    Status,
    SuiteDoc,
    structural_problems,
)

SCORER_VERSION = "2026-07-25.1"


@dataclass
class CaseResult:
    case_id: str
    suite: str
    band: str
    signal: Signal
    provenance: Provenance
    status: Status
    score: float
    cost_usd: Decimal = Decimal(0)
    detail: str = ""
    sealed: bool = False

    @property
    def passed(self) -> bool:
        return self.status is Status.PASS

    def redacted(self) -> dict[str, Any]:
        """Report row. Sealed cases leak nothing recoverable: hashed id, no
        expected/actual detail — the report is uploaded as a CI artifact and
        readable without ever decrypting holdouts/ (see holdouts/README.md)."""
        row = {
            "case_id": self.case_id,
            "suite": self.suite,
            "band": self.band,
            "signal": self.signal.value,
            "provenance": self.provenance.value,
            "status": self.status.value,
            "passed": self.passed,
            "score": self.score,
            "cost_usd": self.cost_usd,
            "detail": self.detail,
            "sealed": self.sealed,
        }
        if self.sealed:
            row["case_id"] = "sealed:" + hashlib.sha256(self.case_id.encode()).hexdigest()[:8]
            row["detail"] = ""
        return row


@dataclass
class Report:
    results: list[CaseResult] = field(default_factory=list)
    dataset_versions: dict[str, str] = field(default_factory=dict)
    snapshot_ids: dict[str, str] = field(default_factory=dict)
    sealed_included: bool = False
    unsnapshotted_suites: list[str] = field(default_factory=list)

    def band(self, name: str, *, signal: Signal | None = None) -> list[CaseResult]:
        return [
            r
            for r in self.results
            if r.band == name and (signal is None or r.signal is signal)
        ]

    def guarantee_pct(self) -> float | None:
        """None when there are no REAL guarantee cases. Previously this returned
        a vacuous 100.0, which is the exact shape of lie this layer exists to
        prevent; the manifest floor is what makes an empty band blocking."""
        band = self.band("guarantee", signal=Signal.REAL)
        if not band:
            return None
        return 100.0 * sum(r.passed for r in band) / len(band)

    def nonauthored_guarantee(self) -> list[CaseResult]:
        return [
            r
            for r in self.band("guarantee", signal=Signal.REAL)
            if r.provenance is not Provenance.AUTHORED
        ]

    def total_cost(self) -> Decimal:
        return sum((r.cost_usd for r in self.results), Decimal(0))

    def cost_per_accepted_case(self) -> Decimal:
        accepted = sum(1 for r in self.results if r.passed)
        if not accepted:
            return Decimal(0)
        return self.total_cost() / accepted

    def _band_dict(self, name: str) -> dict[str, Any]:
        real, mech = self.band(name, signal=Signal.REAL), self.band(name, signal=Signal.MECHANICS)
        out: dict[str, Any] = {
            "real_total": len(real),
            "real_passed": sum(r.passed for r in real),
            "mechanics_total": len(mech),
            "mechanics_passed": sum(r.passed for r in mech),
        }
        if name == "guarantee":
            out["pct"] = self.guarantee_pct()
            out["nonauthored_total"] = len(self.nonauthored_guarantee())
        else:
            out["mean_score"] = (sum(r.score for r in real) / len(real)) if real else None
        return out

    def to_dict(self) -> dict[str, Any]:
        return {
            "scorer_version": SCORER_VERSION,
            "env_fingerprint": f"py{platform.python_version()}",
            "sealed_included": self.sealed_included,
            "dataset_versions": self.dataset_versions,
            "snapshot_ids": self.snapshot_ids,
            "unsnapshotted_suites": self.unsnapshotted_suites,
            "bands": {
                "guarantee": self._band_dict("guarantee"),
                "judgment": self._band_dict("judgment"),
            },
            "cost": {
                "total_usd": self.total_cost(),
                "per_accepted_case_usd": self.cost_per_accepted_case(),
            },
            "cases": [r.redacted() for r in self.results],
        }


def _json_default(obj: Any) -> str:
    """Decimal renders as a decimal STRING, never a float — round-tripping money
    through binary floating point in an auditability product would be absurd."""
    if isinstance(obj, Decimal):
        return str(obj)
    raise TypeError(f"not JSON-serializable: {type(obj).__name__}")


def grade_span_verify(case: AnyCase, ctx: GradeContext) -> Grade:
    assert isinstance(case, SpanVerifyCase)
    verdicts = verify_spans(case.text, case.facts.get)
    actual = [v.verdict.value for v in verdicts]
    expected = list(case.expect_verdicts)
    ok = actual == expected
    return Grade(
        Status.PASS if ok else Status.FAIL,
        1.0 if ok else 0.0,
        f"expected={expected} actual={actual}",
    )


def grade_recorded_route(case: AnyCase, ctx: GradeContext) -> Grade:
    """Compares two values authored in the same case file, so any suite using it
    is `signal: mechanics` until Phase 4 replaces `recorded_route` with genuinely
    recorded agent output."""
    assert isinstance(case, RecordedRouteCase)
    ok = case.recorded_route == case.expected_route
    return Grade(
        Status.PASS if ok else Status.FAIL, 1.0 if ok else 0.0, f"recorded={case.recorded_route}"
    )


GRADERS = {
    "span_verify": grade_span_verify,
    "recorded_route": grade_recorded_route,
    "coverage_definition": grade_coverage_definition,
}


def run_suite(doc: SuiteDoc, report: Report, ctx: GradeContext, sealed: bool = False) -> None:
    report.dataset_versions[doc.suite] = doc.dataset_version
    if doc.corpus is not None:
        report.snapshot_ids[doc.suite] = doc.corpus.snapshot_id
        if doc.corpus.unsnapshotted:
            report.unsnapshotted_suites.append(doc.suite)
    for case in doc.cases:
        grader = GRADERS[case.kind]
        try:
            grade = grader(case, ctx)
        except Exception as exc:  # a broken case is a failed case, loudly
            grade = Grade(Status.ERROR, 0.0, f"grader error: {type(exc).__name__}: {exc}")
        report.results.append(
            CaseResult(
                case_id=case.id,
                suite=doc.suite,
                band=doc.band,
                signal=doc.signal,
                provenance=doc.case_provenance(case),
                status=grade.status,
                score=grade.score,
                cost_usd=grade.cost_usd,
                detail=grade.detail,
                sealed=sealed,
            )
        )


def check_manifest(manifest_path: Path, report: Report, docs: list[SuiteDoc]) -> list[str]:
    """The anti-vacuous-green gate: the committed manifest says which suites MUST
    exist, in which band, at which signal, and how many guarantee cases there are
    at minimum. A renamed file, bad glob, or empty band fails loudly instead of
    scoring 100%."""
    if not manifest_path.is_file():
        return [f"manifest missing: {manifest_path} — refusing to score without one"]
    manifest = yaml.safe_load(manifest_path.read_text())
    problems: list[str] = []
    ran = {r.suite: r for r in report.results}

    for suite, spec in manifest["expected_suites"].items():
        if suite not in ran:
            problems.append(f"expected suite absent: {suite}")
            continue
        expected_band = spec["band"] if isinstance(spec, dict) else spec
        if ran[suite].band != expected_band:
            problems.append(f"suite {suite} band {ran[suite].band!r} != manifest {expected_band!r}")
        if isinstance(spec, dict) and "signal" in spec:
            if ran[suite].signal.value != spec["signal"]:
                problems.append(
                    f"suite {suite} signal {ran[suite].signal.value!r} != manifest "
                    f"{spec['signal']!r} — a suite cannot quietly demote itself out of the "
                    "reported score"
                )

    real_guarantee = report.band("guarantee", signal=Signal.REAL)
    if len(real_guarantee) < int(manifest["min_guarantee_cases"]):
        problems.append(
            f"guarantee band has {len(real_guarantee)} real case(s) < manifest minimum "
            f"{manifest['min_guarantee_cases']} — vacuous 100% is not green"
        )

    floor = int(manifest.get("min_nonauthored_guarantee_cases", 0))
    n_nonauthored = len(report.nonauthored_guarantee())
    if n_nonauthored < floor:
        problems.append(
            f"guarantee band has {n_nonauthored} non-authored case(s) < manifest minimum "
            f"{floor} — the suite is drifting back toward cases we invented"
        )

    max_unsnapshotted = manifest.get("max_unsnapshotted_suites")
    if max_unsnapshotted is not None and len(report.unsnapshotted_suites) > int(max_unsnapshotted):
        problems.append(
            f"{len(report.unsnapshotted_suites)} unsnapshotted suite(s) "
            f"{report.unsnapshotted_suites} > manifest maximum {max_unsnapshotted} — a case "
            "file that does not pin bytes is not reproducible"
        )

    if report.sealed_included:
        sealed_guarantee = [r for r in report.band("guarantee") if r.sealed]
        min_sealed = int(manifest.get("min_sealed_guarantee_cases", 0))
        if len(sealed_guarantee) < min_sealed:
            problems.append(
                f"sealed band ran but contributed {len(sealed_guarantee)} guarantee case(s) "
                f"< manifest minimum {min_sealed} — an empty decrypt must not pass as green"
            )

    problems.extend(_holdout_scope_problems(manifest, docs))
    return problems


def _holdout_scope_problems(manifest: dict[str, Any], docs: list[SuiteDoc]) -> list[str]:
    """Enforce the holdout axis (held-out fiscal year). Straying a golden case
    into the sealed year is the one leak an honest agent commits by accident, so
    it is checked rather than merely documented."""
    reserved = {str(fy) for fy in manifest.get("holdout_fiscal_years", [])}
    if not reserved:
        return []
    exceptions = manifest.get("holdout_year_exceptions", []) or []
    allowed: dict[str, set[str]] = {}
    for exc in exceptions:
        allowed.setdefault(str(exc["fy"]), set()).update(str(a) for a in exc.get("agencies", []))

    problems: list[str] = []
    for doc in docs:
        corpus = doc.corpus
        if corpus is None or corpus.scope.value != "golden":
            continue
        for fy in corpus.fiscal_years:
            if fy not in reserved:
                continue
            permitted = allowed.get(fy, set())
            stray = [a for a in corpus.agencies if a not in permitted]
            if stray or not corpus.agencies:
                problems.append(
                    f"suite {doc.suite}: golden scope claims FY{fy}, reserved for the sealed "
                    f"holdout, for agencies {stray or ['<unscoped>']} not in the exception list "
                    f"{sorted(permitted)}"
                )
    return problems


def _parse_suite(
    raw: dict[str, Any], origin: str, sealed: bool
) -> tuple[SuiteDoc | None, list[str]]:
    try:
        doc = SuiteDoc.model_validate(raw)
    except ValidationError as exc:
        return None, [f"invalid suite file {origin}: {exc.error_count()} error(s): {exc}"]
    return doc, structural_problems(doc, sealed=sealed)


def load_plain_suites(cases_dir: Path) -> tuple[list[SuiteDoc], list[str]]:
    docs, problems = [], []
    for path in sorted(cases_dir.glob("*.yaml")):
        if path.name == "manifest.yaml":
            continue
        doc, probs = _parse_suite(yaml.safe_load(path.read_text()), path.name, sealed=False)
        problems.extend(probs)
        if doc is not None:
            docs.append(doc)
    return docs, problems


def load_sealed_suites(
    holdouts_dir: Path, key_env: str
) -> tuple[list[SuiteDoc] | None, list[str]]:
    """Returns (None, []) when the key is absent — sealed, skipped, expected
    outside CI. A missing holdouts DIRECTORY is a different failure and is
    returned as a blocking problem: the directory is committed, so its absence
    means a bad path, not a benign local run. Conflating the two turned a path
    bug into a reassuring green message."""
    if not holdouts_dir.is_dir():
        return None, [
            f"holdouts directory not found: {holdouts_dir} — it is committed to the repo, so "
            "this is a path bug, not an expected local skip"
        ]
    key = os.environ.get(key_env)
    if not key:
        return None, []
    from pyrage import decrypt as age_decrypt
    from pyrage import x25519

    identity = x25519.Identity.from_str(key.strip())
    docs, problems = [], []
    for path in sorted(holdouts_dir.glob("*.age")):
        raw = yaml.safe_load(age_decrypt(path.read_bytes(), [identity]))
        doc, probs = _parse_suite(raw, path.name, sealed=True)
        problems.extend(probs)
        if doc is not None:
            docs.append(doc)
    return docs, problems


def _git(*args: str) -> str | None:
    try:
        out = subprocess.run(
            ["git", *args], capture_output=True, text=True, timeout=10, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=Path, default=Path("evals/cases"))
    ap.add_argument("--holdouts", type=Path, default=Path("../../holdouts"))
    ap.add_argument("--key-env", default="ATTEST_HOLDOUT_KEY")
    ap.add_argument("--report", type=Path, default=Path("evals/report.json"))
    ap.add_argument("--manifest", type=Path, default=Path("evals/cases/manifest.yaml"))
    ap.add_argument("--history", type=Path, default=Path("evals/history.jsonl"))
    ap.add_argument("--delta", type=Path, default=Path("evals/delta.md"))
    ap.add_argument(
        "--record",
        action="store_true",
        help="append this run to the committed history. A recorded run is one 'gate' for "
        "the M-consecutive-gates promotion rule; CI does not record.",
    )
    args = ap.parse_args(argv)

    report = Report()
    ctx = GradeContext(cases_dir=args.cases)
    problems: list[str] = []

    plain_docs, plain_problems = load_plain_suites(args.cases)
    problems.extend(plain_problems)
    for doc in plain_docs:
        run_suite(doc, report, ctx)

    sealed_docs, sealed_problems = load_sealed_suites(args.holdouts, args.key_env)
    problems.extend(sealed_problems)
    if sealed_docs is None:
        if not sealed_problems:
            print("holdout sealed — skipped (no decrypt key in env; expected outside CI)")
    else:
        report.sealed_included = True
        for doc in sealed_docs:
            run_suite(doc, report, ctx, sealed=True)

    problems.extend(check_manifest(args.manifest, report, plain_docs + (sealed_docs or [])))

    args.report.parent.mkdir(parents=True, exist_ok=True)
    payload = report.to_dict()
    args.report.write_text(json.dumps(payload, indent=2, default=_json_default))

    g, j = payload["bands"]["guarantee"], payload["bands"]["judgment"]
    pct = f"{g['pct']:.1f}%" if g["pct"] is not None else "n/a"
    print(
        f"Band 1 (guarantee): {g['real_passed']}/{g['real_total']} = {pct}  [must be 100]"
        f"  ({g['nonauthored_total']} non-authored, {g['mechanics_total']} mechanics excluded)"
    )
    mean = f"{j['mean_score']:.3f}" if j["mean_score"] is not None else "n/a"
    print(
        f"Band 2 (judgment):  n={j['real_total']} real mean={mean}  [reported, climbs]"
        f"  ({j['mechanics_total']} mechanics excluded)"
    )
    cost = payload["cost"]
    print(f"Cost: ${cost['total_usd']} total · ${cost['per_accepted_case_usd']} / accepted case")
    for r in report.results:
        if not r.passed:
            row = r.redacted()
            print(f"  {row['status'].upper()} {r.band}/{r.suite}/{row['case_id']}: {row['detail']}")

    # The gate verdict is computed BEFORE anything is written to history. A run
    # that exits nonzero must never be appended: `--record` defines one "gate"
    # for the M-consecutive-gates promotion rule in AUTOMATION_BOUNDARY.md, and
    # a manifest problem (vanished suite, empty sealed band, golden case in the
    # holdout year) leaves bands.guarantee.pct at 100.0 — so a red run recorded
    # as green would be indistinguishable from a real gate forever after.
    verdict = _verdict(report, problems)

    record = evalhistory.RunRecord.from_report(
        gate_run_id=str(uuid.uuid4()),
        payload=payload,
        results=[r.redacted() for r in report.results],
        git_sha=_git("rev-parse", "HEAD"),
        git_dirty=bool(_git("status", "--porcelain")),
        passed=verdict.ok,
        problems=verdict.reasons,
    )
    baseline = evalhistory.load_last(args.history)
    delta = evalhistory.compare(baseline, record)
    print("\n" + evalhistory.summary_line(delta))
    args.delta.parent.mkdir(parents=True, exist_ok=True)
    args.delta.write_text(evalhistory.markdown(delta))

    if args.record:
        if verdict.ok:
            ratchet = evalhistory.ratchet_problems(baseline, record)
            if ratchet:
                verdict = _Verdict(False, list(ratchet))
            else:
                evalhistory.append(args.history, record)
                print(f"recorded to {args.history} (counts as one gate for promotion)")
        if not verdict.ok:
            print(
                "REFUSING TO RECORD a run that did not pass — a red run must never "
                "count as a promotion gate.",
                file=sys.stderr,
            )

    for reason in verdict.reasons:
        print(reason, file=sys.stderr)
    return 0 if verdict.ok else 1


@dataclass(frozen=True)
class _Verdict:
    ok: bool
    reasons: list[str]


def _verdict(report: Report, problems: list[str]) -> _Verdict:
    reasons = [f"MANIFEST: {p}" for p in problems]
    pct = report.guarantee_pct()
    if pct is None:
        reasons.append(
            "BAND 1 has no real cases — refusing to report green on an empty guarantee band."
        )
    elif pct < 100.0:
        reasons.append("BAND 1 REGRESSION — blocking.")
    # Signal governs aggregation, never gating: a MECHANICS guarantee case going
    # red means the runner itself is broken, which must block even though its
    # score is excluded from the reported percentage. Band 2 still never blocks.
    if any(not r.passed for r in report.band("guarantee", signal=Signal.MECHANICS)):
        reasons.append("BAND 1 mechanics fixture failed — the runner is broken. Blocking.")
    return _Verdict(not reasons, reasons)


if __name__ == "__main__":
    raise SystemExit(main())
