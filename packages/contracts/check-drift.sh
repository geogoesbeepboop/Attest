#!/usr/bin/env bash
# The contract-drift gate: fails when the committed TS contract no longer
# matches what the live FastAPI app declares. This is the seam that keeps
# "API and data contracts" a visible artifact instead of a claim.
set -euo pipefail
cd "$(dirname "$0")"
FRESH="$(mktemp "${TMPDIR:-/tmp}/attest-schema.XXXXXX").d.ts"
trap 'rm -f "$FRESH"' EXIT

./generate.sh "$FRESH" >/dev/null

if ! diff -u src/schema.d.ts "$FRESH" > /dev/null; then
  echo "CONTRACT DRIFT: apps/api OpenAPI no longer matches packages/contracts/src/schema.d.ts" >&2
  echo "Run: pnpm --filter @attest/contracts generate  (then commit the result)" >&2
  diff -u src/schema.d.ts "$FRESH" | head -40 >&2 || true
  exit 1
fi
echo "contract in sync"
