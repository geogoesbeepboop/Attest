from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from attest.warrant.scopes import Scope


@dataclass(frozen=True)
class Tool:
    """A capability an agent may request. The scope is what Warrant authorizes;
    the fn is what the broker executes on an allow. Tool definitions live with
    the product code, never with the agent prompt (tool descriptions are
    untrusted inputs when they come from anywhere else)."""

    name: str
    scope: Scope
    fn: Callable[..., Any]
