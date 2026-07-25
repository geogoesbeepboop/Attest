#!/usr/bin/env bash
# Regenerate the TS contract from the FastAPI app's OpenAPI schema.
# Usage: ./generate.sh [out.d.ts]
set -euo pipefail
cd "$(dirname "$0")"
OUT="${1:-src/schema.d.ts}"
TMP_JSON="$(mktemp "${TMPDIR:-/tmp}/attest-openapi.XXXXXX")"
trap 'rm -f "$TMP_JSON"' EXIT

(cd ../../apps/api && uv run python -c "
import json
from attest.api.main import app
print(json.dumps(app.openapi(), indent=2, sort_keys=True))
") > "$TMP_JSON"

mkdir -p "$(dirname "$OUT")"
pnpm exec openapi-typescript "$TMP_JSON" -o "$OUT" >/dev/null
echo "generated $OUT from live OpenAPI schema"
