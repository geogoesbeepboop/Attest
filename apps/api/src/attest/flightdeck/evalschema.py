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

import re
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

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


SNAPSHOT_ID_RE = re.compile(r"^[a-z0-9]+-fy[0-9_]+-\d{8}T\d{6}Z-[0-9a-f]{12}$")
"""`{corpus}-fy{years}-{iso8601Z}-{sha256[:12]}` (architecture spec, decision
21). Validated so `max_unsnapshotted_suites: 0` — the first acceptance line of
the Phase-1a contract — cannot be satisfied by inventing a string that merely
lacks the sentinel prefix."""


class CorpusRef(Strict):
    snapshot_id: str
    fiscal_years: tuple[str, ...]
    """Required and non-empty: an omitted year list silently bypassed the
    holdout-year check, which only ever iterated declared years."""
    agencies: tuple[str, ...] = ()
    scope: Scope

    @field_validator("fiscal_years")
    @classmethod
    def _years_present(cls, v: tuple[str, ...]) -> tuple[str, ...]:
        if not v:
            raise ValueError("fiscal_years must list at least one year")
        return v

    @field_validator("snapshot_id")
    @classmethod
    def _snapshot_shape(cls, v: str) -> str:
        if v.startswith(UNSNAPSHOTTED_PREFIX):
            if len(v) <= len(UNSNAPSHOTTED_PREFIX):
                raise ValueError(f"{UNSNAPSHOTTED_PREFIX} sentinel must state a reason")
            return v
        if not SNAPSHOT_ID_RE.match(v):
            raise ValueError(
                f"snapshot_id {v!r} is neither the {UNSNAPSHOTTED_PREFIX}<reason> sentinel nor "
                "the pinned form {corpus}-fy{years}-{iso8601Z}-{sha256[:12]}"
            )
        return v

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
    no_corpus_reason: str | None = None
    """Exactly one of `corpus` / `no_corpus_reason` is required. Corpus used to
    be optional for authored suites, which left the holdout-year check with a
    trivial bypass: an agent hand-writing a case from figures it saw for a
    sealed year would correctly label it `authored`, take the no-corpus path,
    and never be checked. Declining to declare a corpus is now a statement
    someone has to write down and a reviewer can see."""
    cases: tuple[AnyCase, ...]

    def case_provenance(self, case: BaseCase) -> Provenance:
        return case.provenance or self.provenance


GRADER_SIGNAL: dict[str, Signal] = {
    # A grader's signal is a property of the GRADER, not of the suite that uses
    # it: `signal: real` means the verdict depends on code or data outside the
    # case file, and only the grader determines that. Leaving it self-declared
    # let a future suite inflate — declare `real` over a tautological grader and
    # Band 2 starts printing a climbing mean that is true by construction, the
    # exact defect this whole round exists to delete. A suite still declares its
    # signal (it should be readable in the case file), but a declaration that
    # disagrees with the grader is a blocking problem.
    "span_verify": Signal.REAL,  # calls attest.core.spans.verify_spans
    "coverage_definition": Signal.REAL,  # calls attest.core.coverage + a fixture
    "recorded_route": Signal.MECHANICS,  # compares two constants in the case file
}


def structural_problems(doc: SuiteDoc, *, sealed: bool) -> list[str]:
    """Cross-field rules that Pydantic types alone cannot express. Returned as
    strings so they join the manifest problems and block identically."""
    problems: list[str] = []
    where = f"suite {doc.suite}"

    if doc.corpus is None and doc.no_corpus_reason is None:
        problems.append(
            f"{where}: declare either a corpus block or no_corpus_reason — silently having "
            "no corpus is how a case skips the holdout-year check"
        )
    if doc.corpus is not None and doc.no_corpus_reason is not None:
        problems.append(f"{where}: declares both a corpus and no_corpus_reason — pick one")
    # A recorded/sampled suite makes a claim about DATA and must always pin
    # which. Only an authored suite (a claim about code) may opt out.
    if doc.provenance is not Provenance.AUTHORED and doc.corpus is None:
        problems.append(
            f"{where}: provenance={doc.provenance.value} requires a corpus block — a suite "
            "claiming to speak for real data must pin which data, and may not opt out"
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
        derived = GRADER_SIGNAL.get(case.kind)
        if derived is not None and derived is not doc.signal:
            problems.append(
                f"{where}/{case.id}: suite declares signal={doc.signal.value} but grader "
                f"{case.kind!r} is {derived.value} — signal is a property of the grader, not "
                "a claim a suite can make about itself"
            )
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
