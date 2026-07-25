#!/usr/bin/env bash
# The behavior-eval gate (anatomy §4, surface 2 of 3): Flightdeck's two-band
# report. Band 1 (saturating guarantees) below 100% exits nonzero — that
# regression blocks. Band 2 (climbing judgment) reports. The sealed holdout
# band runs only where ATTEST_HOLDOUT_KEY exists (CI); locally it prints
# "holdout sealed — skipped" — loud, never silently green.
set -euo pipefail
cd "$(dirname "$0")/apps/api"

# `python -m attest.flightdeck`, never `...flightdeck.evalrunner`: invoking the
# runner module directly makes it __main__ AND an importable module, giving two
# copies of every enum. See flightdeck/__main__.py.
uv run python -m attest.flightdeck "$@"
echo "report: apps/api/evals/report.json"
