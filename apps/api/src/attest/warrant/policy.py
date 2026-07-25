from dataclasses import dataclass

from attest.warrant.scopes import GRANTED, Scope


@dataclass(frozen=True)
class Decision:
    allowed: bool
    agent: str
    scope: Scope
    reason: str


class WarrantPolicy:
    """Deny-by-default: no mandate entry → denied. There is no allow-all mode."""

    def __init__(self, granted: dict[str, frozenset[Scope]] | None = None) -> None:
        self._granted = GRANTED if granted is None else granted

    def check(self, agent: str, scope: Scope) -> Decision:
        granted = self._granted.get(agent)
        if granted is None:
            return Decision(False, agent, scope, "unknown agent: deny by default")
        if scope not in granted:
            return Decision(False, agent, scope, "scope not in mandate: deny by default")
        return Decision(True, agent, scope, "scope granted")
