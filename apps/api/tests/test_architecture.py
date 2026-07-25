"""The import-lint boundary test (decision #14): nothing under attest/agents
imports side-effectful clients directly — including via relative imports or
dynamic import machinery. In a modular monolith the ToolBroker chokepoint is a
code boundary; this test is part of what makes that claim honest. The matcher
itself is proven against planted violations below (a verifier that has never
caught anything is not a verifier). Do not weaken the denylist; extend it when
new clients arrive.

Known residual (documented, not hidden): the lint scans src/attest/agents/**
only, so the boundary also relies on the convention that agent step functions
live in that package. Making broker-less side effects a *type* error is a
Phase-2 candidate (typed step signatures)."""

import ast
from pathlib import Path

SRC = Path(__file__).parent.parent / "src"
AGENTS_DIR = SRC / "attest" / "agents"

DENYLIST = {
    "sqlalchemy",
    "psycopg",
    "httpx",
    "requests",
    "anthropic",
    "urllib",
    "socket",
    "importlib",
    "attest.db",
    "attest.flightdeck.pg",
    "attest.warrant.pg",
}


def _module_name(path: Path) -> str:
    return ".".join(path.relative_to(SRC).with_suffix("").parts)


def _imports_of_source(source: str, module_name: str) -> set[str]:
    """All modules a source file references — absolute imports, relative
    imports resolved against the file's package, and dynamic __import__."""
    tree = ast.parse(source)
    package_parts = module_name.split(".")[:-1]
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if node.module:
                    found.add(node.module)
            else:
                base = package_parts[: len(package_parts) - (node.level - 1)]
                found.add(".".join([*base, node.module] if node.module else base))
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "__import__"
        ):
            found.add("__import__")
    return found


def _violations_in(source: str, module_name: str) -> list[str]:
    hits = []
    for imp in _imports_of_source(source, module_name):
        if imp == "__import__" or any(
            imp == d or imp.startswith(d + ".") for d in DENYLIST
        ):
            hits.append(imp)
    return sorted(hits)


def scan_agents_package() -> list[str]:
    violations: list[str] = []
    for py in AGENTS_DIR.rglob("*.py"):
        mod = _module_name(py)
        for imp in _violations_in(py.read_text(), mod):
            violations.append(f"{mod} imports {imp}")
    return violations


def test_agents_package_never_imports_side_effect_clients() -> None:
    assert scan_agents_package() == [], (
        "agents/ must reach side effects only through the ToolBroker and injected "
        "interfaces"
    )


def test_agents_dir_exists_so_this_test_cannot_pass_vacuously() -> None:
    assert AGENTS_DIR.is_dir()
    assert list(AGENTS_DIR.rglob("*.py")), "agents package unexpectedly empty"


# --- planted violations: prove the matcher catches what it claims ---

FAKE_MODULE = "attest.agents.fake_agent.steps"  # package: attest.agents.fake_agent


def test_planted_absolute_import_is_caught() -> None:
    assert _violations_in("from attest.db import session", FAKE_MODULE) == ["attest.db"]
    assert _violations_in("import sqlalchemy", FAKE_MODULE) == ["sqlalchemy"]


def test_planted_relative_import_is_caught() -> None:
    """`from ...db import session` inside attest/agents/fake_agent resolves to
    attest.db — the evasion route the first version of this lint missed."""
    assert _violations_in("from ...db import session", FAKE_MODULE) == ["attest.db"]
    assert _violations_in("from ...warrant.pg import PgReceiptSink", FAKE_MODULE) == [
        "attest.warrant.pg"
    ]


def test_planted_dynamic_import_is_caught() -> None:
    assert _violations_in("db = __import__('sqlalchemy')", FAKE_MODULE) == ["__import__"]
    assert _violations_in(
        "import importlib\nm = importlib.import_module('attest.db')", FAKE_MODULE
    ) == ["importlib"]


def test_clean_source_is_not_flagged() -> None:
    clean = "from attest.flightdeck.ledger import LedgerWriter\nfrom ..harness.tools import Tool"
    assert _violations_in(clean, FAKE_MODULE) == []
