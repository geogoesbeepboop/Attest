"""Flightdeck's pytest-independent eval runner (decision #13: custom, two-band).

Band semantics (IDEATION §0, two-band doctrine):
- guarantee — saturating, verifier-owned. Anything below 100% FAILS the gate
  (exit 1). "Same score, N× cheaper" is the expected model-upgrade result here.
- judgment — climbing metrics. Reported as scores/trends; never blocks in the
  skeleton (drift quarantine arrives with live agents).

Case files are versioned YAML; sealed holdouts are the same schema encrypted
with age (via pyrage) under holdouts/ — decryptable only where the key env var
exists (CI). Locally the runner prints "holdout sealed — skipped": sealed
absence is loud, never silently green.

Skeleton scope: graders are deterministic (span_verify exercises the real span
verifier; recorded_route replays recorded outputs, L1-style). DB persistence of
eval_runs rows arrives with live agent suites.
"""

import argparse
import hashlib
import json
import os
import platform
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from attest.core.spans import verify_spans

SCORER_VERSION = "2026-07-24.1"


@dataclass
class CaseResult:
    case_id: str
    suite: str
    band: str
    passed: bool
    score: float
    detail: str = ""
    sealed: bool = False

    def redacted(self) -> dict[str, Any]:
        """Report row. Sealed cases leak nothing recoverable: hashed id, no
        expected/actual detail — the report is uploaded as a CI artifact and
        readable without ever decrypting holdouts/ (see holdouts/README.md)."""
        if not self.sealed:
            return self.__dict__
        return {
            "case_id": "sealed:" + hashlib.sha256(self.case_id.encode()).hexdigest()[:8],
            "suite": self.suite,
            "band": self.band,
            "passed": self.passed,
            "score": self.score,
            "detail": "",
            "sealed": True,
        }


@dataclass
class Report:
    results: list[CaseResult] = field(default_factory=list)
    dataset_versions: dict[str, str] = field(default_factory=dict)
    sealed_included: bool = False

    def band(self, name: str) -> list[CaseResult]:
        return [r for r in self.results if r.band == name]

    def guarantee_pct(self) -> float:
        band = self.band("guarantee")
        if not band:
            return 100.0
        return 100.0 * sum(r.passed for r in band) / len(band)

    def to_dict(self) -> dict[str, Any]:
        judgment = self.band("judgment")
        return {
            "scorer_version": SCORER_VERSION,
            "env_fingerprint": f"py{platform.python_version()}",
            "sealed_included": self.sealed_included,
            "dataset_versions": self.dataset_versions,
            "bands": {
                "guarantee": {
                    "total": len(self.band("guarantee")),
                    "passed": sum(r.passed for r in self.band("guarantee")),
                    "pct": self.guarantee_pct(),
                },
                "judgment": {
                    "total": len(judgment),
                    "mean_score": (
                        sum(r.score for r in judgment) / len(judgment) if judgment else None
                    ),
                },
            },
            "cases": [r.redacted() for r in self.results],
        }


def grade_span_verify(case: dict[str, Any]) -> tuple[bool, float, str]:
    facts: dict[str, str] = case["facts"]
    verdicts = verify_spans(case["text"], facts.get)
    actual = [v.verdict.value for v in verdicts]
    expected = case["expect_verdicts"]
    ok = actual == expected
    return ok, 1.0 if ok else 0.0, f"expected={expected} actual={actual}"


def grade_recorded_route(case: dict[str, Any]) -> tuple[bool, float, str]:
    ok = case["recorded_route"] == case["expected_route"]
    return ok, 1.0 if ok else 0.0, f"recorded={case['recorded_route']}"


GRADERS = {
    "span_verify": grade_span_verify,
    "recorded_route": grade_recorded_route,
}


def run_suite(doc: dict[str, Any], report: Report, sealed: bool = False) -> None:
    suite, band = doc["suite"], doc["band"]
    report.dataset_versions[suite] = str(doc["dataset_version"])
    for case in doc["cases"]:
        grader = GRADERS[case["kind"]]
        try:
            passed, score, detail = grader(case)
        except Exception as exc:  # a broken case is a failed case, loudly
            passed, score, detail = False, 0.0, f"grader error: {exc}"
        report.results.append(CaseResult(case["id"], suite, band, passed, score, detail, sealed))


def check_manifest(manifest_path: Path, report: Report) -> list[str]:
    """The anti-vacuous-green gate: the committed manifest says which suites
    MUST exist and how many guarantee cases there are at minimum. A renamed
    file, bad glob, or empty band fails loudly instead of scoring 100%."""
    if not manifest_path.is_file():
        return [f"manifest missing: {manifest_path} — refusing to score without one"]
    manifest = yaml.safe_load(manifest_path.read_text())
    problems: list[str] = []
    ran = {r.suite: r.band for r in report.results}
    for suite, band in manifest["expected_suites"].items():
        if suite not in ran:
            problems.append(f"expected suite absent: {suite}")
        elif ran[suite] != band:
            problems.append(f"suite {suite} band {ran[suite]!r} != manifest {band!r}")
    n_guarantee = len(report.band("guarantee"))
    if n_guarantee < int(manifest["min_guarantee_cases"]):
        problems.append(
            f"guarantee band has {n_guarantee} case(s) < manifest minimum "
            f"{manifest['min_guarantee_cases']} — vacuous 100% is not green"
        )
    return problems


def load_plain_suites(cases_dir: Path) -> list[dict[str, Any]]:
    return [
        yaml.safe_load(p.read_text())
        for p in sorted(cases_dir.glob("*.yaml"))
        if p.name != "manifest.yaml"
    ]


def load_sealed_suites(holdouts_dir: Path, key_env: str) -> list[dict[str, Any]] | None:
    """Returns None when the key is absent (sealed — skipped)."""
    key = os.environ.get(key_env)
    if not key:
        return None
    from pyrage import decrypt as age_decrypt
    from pyrage import x25519

    identity = x25519.Identity.from_str(key.strip())
    docs = []
    for p in sorted(holdouts_dir.glob("*.age")):
        docs.append(yaml.safe_load(age_decrypt(p.read_bytes(), [identity])))
    return docs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=Path, default=Path("evals/cases"))
    ap.add_argument("--holdouts", type=Path, default=Path("../../holdouts"))
    ap.add_argument("--key-env", default="ATTEST_HOLDOUT_KEY")
    ap.add_argument("--report", type=Path, default=Path("evals/report.json"))
    ap.add_argument("--manifest", type=Path, default=Path("evals/cases/manifest.yaml"))
    args = ap.parse_args(argv)

    report = Report()
    for doc in load_plain_suites(args.cases):
        run_suite(doc, report)

    sealed = load_sealed_suites(args.holdouts, args.key_env) if args.holdouts.is_dir() else None
    if sealed is None:
        print("holdout sealed — skipped (no decrypt key in env; expected outside CI)")
    else:
        report.sealed_included = True
        for doc in sealed:
            run_suite(doc, report, sealed=True)

    problems = check_manifest(args.manifest, report)

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report.to_dict(), indent=2))

    d = report.to_dict()
    g, j = d["bands"]["guarantee"], d["bands"]["judgment"]
    print(f"Band 1 (guarantee): {g['passed']}/{g['total']} = {g['pct']:.1f}%  [must be 100]")
    mean = f"{j['mean_score']:.3f}" if j["mean_score"] is not None else "n/a"
    print(f"Band 2 (judgment):  n={j['total']} mean={mean}  [reported, climbs]")
    for r in report.results:
        if not r.passed:
            row = r.redacted()
            print(f"  FAIL {r.band}/{r.suite}/{row['case_id']}: {row['detail']}")

    if problems:
        for prob in problems:
            print(f"MANIFEST: {prob}", file=sys.stderr)
        return 1
    if report.guarantee_pct() < 100.0:
        print("BAND 1 REGRESSION — blocking.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
