"""The import-lint boundary test (decision #14): nothing under attest/agents
imports side-effectful clients directly. In a modular monolith the ToolBroker
chokepoint is a code boundary — this test is part of what makes that claim
honest. Do not weaken the denylist; extend it when new clients arrive."""

import ast
from pathlib import Path

AGENTS_DIR = Path(__file__).parent.parent / "src" / "attest" / "agents"

DENYLIST = {
    "sqlalchemy",
    "psycopg",
    "httpx",
    "requests",
    "anthropic",
    "urllib",
    "socket",
    "attest.db",
    "attest.flightdeck.pg",
    "attest.warrant.pg",
}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def test_agents_package_never_imports_side_effect_clients() -> None:
    violations: list[str] = []
    for py in AGENTS_DIR.rglob("*.py"):
        for imp in _imports(py):
            if any(imp == d or imp.startswith(d + ".") for d in DENYLIST):
                violations.append(f"{py.relative_to(AGENTS_DIR)} imports {imp}")
    assert not violations, (
        "agents/ must reach side effects only through the ToolBroker and injected "
        f"interfaces; direct imports found: {violations}"
    )


def test_agents_dir_exists_so_this_test_cannot_pass_vacuously() -> None:
    assert AGENTS_DIR.is_dir()
    assert list(AGENTS_DIR.rglob("*.py")), "agents package unexpectedly empty"
