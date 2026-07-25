"""Typed schema for eval suite files (locked 2026-07-25, eval-infra round).

Case files were untyped dicts: a misspelled `provenance:` was silently ignored
and a misspelled `expect_verdicts` surfaced as an uncaught KeyError traceback.
Both are silent-green paths in a layer whose entire job is refusing to be
silently green. Everything here is `extra="forbid"`, so an unrecognised key is
a loud validation problem routed through the same channel as manifest problems.

Three fields carry doctrine and are worth reading before you add a suite:

`signal` — a suite is REAL iff its grader's verdict depends on code or data
OUTSIDE the case file. `span_verify` calls `core.spans.verify_spans` (real);
a grader comparing two constants authored in the same file is MECHANICS. Only
real cases aggregate into a reported band score, so the runner can never print
a number that was true by construction. Mechanics cases still BLOCK on failure
— a broken fixture means a broken runner.

`provenance` — these are not synonyms:
  authored — a human wrote input and expectation. Tests the component; carries
             no distributional claim whatsoever.
  recorded — input captured from a real run or real source, expectation
             adjudicated by a human. A bug museum: deliberately biased toward
             known failures, so precision over it means nothing.
  sampled  — drawn by a defined procedure from a defined corpus snapshot. The
             ONLY provenance that supports a statistical claim, which is why
             AUTOMATION_BOUNDARY.md measures promotion precision over sampled
             holdout cases and nothing else.

`corpus` — binds a suite to fiscal years, agencies, and a content-hashed
snapshot. `dataset_version` versions the CASE FILE; `snapshot_id` versions the
DATA. They are different things and were previously conflated. The budget
dataset republishes ~3x/year and Checkbook is live, so a case file that does
not pin bytes is not reproducible.

`Status`/`Grade`/`GradeContext` live here rather than in the runner for a
mundane but load-bearing reason: `evals.sh` invokes the runner as
`python -m attest.flightdeck.evalrunner`, which loads that module twice — once
as `__main__`, once when a grader module imports it back. Enum members from the
two copies are not identical, so `status is Status.PASS` silently returned False
for every grader that lived outside the runner. Shared vocabulary belongs in a
module nobody executes. Regression test: `test_evalrunner_module_entrypoint`.
"""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

UNSNAPSHOTTED_PREFIX = "unsnapshotted:"
"""Sentinel for suites authored before the Phase-1a snapshot pipeline exists.
Counted and reported every run; `max_unsnapshotted_suites` in the manifest
ratchets it to zero in Phase 1a."""


class Status(StrEnum):
    """Grader outcome. ERROR (the grader itself blew up) is distinct from FAIL —
    `flightdeck.eval_runs.passed` has always promised pass|fail|error and could
    never emit the third."""

    PASS = "pass"
    FAIL = "fail"
    ERROR = "error"


@dataclass(frozen=True)
class GradeContext:
    """What a grader needs from the runner beyond its own case."""

    cases_dir: Path


@dataclass(frozen=True)
class Grade:
    status: Status
    score: float
    detail: str = ""
    cost_usd: Decimal = Decimal(0)
    """Reported BY the grader — only a model-backed grader knows what it spent.
    Deterministic graders are free and say so."""

    @property
    def passed(self) -> bool:
        return self.status is Status.PASS


class Signal(StrEnum):
    REAL = "real"
    MECHANICS = "mechanics"


class Provenance(StrEnum):
    AUTHORED = "authored"
    RECORDED = "recorded"
    SAMPLED = "sampled"


class Scope(StrEnum):
    GOLDEN = "golden"
    HOLDOUT = "holdout"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CaseSource(Strict):
    """Where a non-authored case came from. Required for recorded/sampled: a
    case claiming to come from reality must say from where, or the claim is
    unfalsifiable."""

    origin: str
    """Human-readable provenance, e.g. 'phase0/kill_test_report.md Run 2'."""
    captured_at: str
    adjudicated_by: str | None = None


class CorpusRef(Strict):
    snapshot_id: str
    fiscal_years: tuple[str, ...] = ()
    agencies: tuple[str, ...] = ()
    scope: Scope

    @property
    def unsnapshotted(self) -> bool:
        return self.snapshot_id.startswith(UNSNAPSHOTTED_PREFIX)


class BaseCase(Strict):
    id: str
    provenance: Provenance | None = None
    """Overrides the suite default for this case."""
    source: CaseSource | None = None
    note: str | None = None


class SpanVerifyCase(BaseCase):
    kind: Literal["span_verify"]
    text: str
    facts: dict[str, str]
    expect_verdicts: tuple[str, ...]


class RecordedRouteCase(BaseCase):
    kind: Literal["recorded_route"]
    question: str
    recorded_route: str
    expected_route: str


class CoverageDefinitionCase(BaseCase):
    kind: Literal["coverage_definition"]
    fixture: str
    """Path to a fixture file, relative to the cases directory."""
    agency: str
    assertion: Literal["expense_side_coverage", "excluded_dollars", "category_coverage"]
    expect: str
    """Decimal string. Compared with `tolerance`; never parsed as float."""
    tolerance: str = "0"
    category: str | None = None
    """Required when assertion is category_coverage."""


AnyCase = Annotated[
    SpanVerifyCase | RecordedRouteCase | CoverageDefinitionCase,
    Field(discriminator="kind"),
]


class SuiteDoc(Strict):
    suite: str
    band: Literal["guarantee", "judgment"]
    signal: Signal
    """No default: every suite states plainly whether its score means anything."""
    dataset_version: str
    provenance: Provenance
    """Suite-level default; individual cases may override."""
    corpus: CorpusRef | None = None
    cases: tuple[AnyCase, ...]

    def case_provenance(self, case: BaseCase) -> Provenance:
        return case.provenance or self.provenance


def structural_problems(doc: SuiteDoc, *, sealed: bool) -> list[str]:
    """Cross-field rules that Pydantic types alone cannot express. Returned as
    strings so they join the manifest problems and block identically."""
    problems: list[str] = []
    where = f"suite {doc.suite}"

    # Corpus is required by PROVENANCE, not by signal. An authored suite makes a
    # claim about code (span_binding tests the verifier and has no corpus at
    # all); a recorded/sampled suite makes a claim about data and must say which.
    if doc.provenance is not Provenance.AUTHORED and doc.corpus is None:
        problems.append(
            f"{where}: provenance={doc.provenance.value} requires a corpus block — a suite "
            "claiming to speak for real data must pin which data"
        )

    if doc.corpus is not None:
        if sealed and doc.corpus.scope is not Scope.HOLDOUT:
            problems.append(f"{where}: sealed suite must declare scope=holdout")
        if not sealed and doc.corpus.scope is Scope.HOLDOUT:
            problems.append(
                f"{where}: plain (unencrypted) suite declares scope=holdout — a holdout "
                "that lives in the open is not a holdout"
            )

    for case in doc.cases:
        prov = doc.case_provenance(case)
        if prov is not Provenance.AUTHORED and case.source is None:
            problems.append(
                f"{where}/{case.id}: provenance={prov.value} requires a source block "
                "(an unfalsifiable claim to reality is worse than an authored case)"
            )
        # A sealed suite must be self-contained: an external fixture path leaks
        # holdout content by reference even though the case file is encrypted.
        if sealed and isinstance(case, CoverageDefinitionCase):
            problems.append(
                f"{where}/{case.id}: sealed suites may not reference external fixtures "
                f"({case.fixture!r}) — the seal must not leak by reference"
            )

    return problems
