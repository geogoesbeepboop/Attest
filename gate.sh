#!/usr/bin/env bash
# The build gate (anatomy §4, surface 1 of 3): proves local code-health
# properties. Blocks commit/merge when red. It is NOT authorization (Warrant
# is) and it does NOT measure agent quality (evals.sh does).
set -euo pipefail
cd "$(dirname "$0")"

step() { printf '\n\033[1m== %s ==\033[0m\n' "$1"; }

step "postgres (docker compose)"
docker compose -f infra/docker-compose.yml up -d --wait db

step "api: ruff"
(cd apps/api && uv run ruff check .)

step "api: mypy (strict)"
(cd apps/api && uv run mypy)

step "api: migrations to head"
(cd apps/api && uv run alembic upgrade head)

# tables.py is the declared source of truth and 0001 create_all's it wholesale,
# so drift between the two was previously undetected.
step "api: migration drift (alembic check)"
(cd apps/api && uv run alembic check)

step "api: pytest (all, incl. db-marked)"
(cd apps/api && uv run pytest -q)

step "contracts: drift check"
pnpm --silent contracts:check

step "web: typecheck"
pnpm --silent web:typecheck

step "web: build"
pnpm --silent web:build > /dev/null

printf '\n\033[32mGATE GREEN\033[0m\n'
