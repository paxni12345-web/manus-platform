"""Abstract base classes for SaaS connectors and their tool definitions.

Callers: Concrete connector implementations, ConnectorRegistry, ConnectorService.
Constraints: Subclasses must declare spec and implement tools() and healthcheck().
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from packages.contracts.connector import ConnectorAccount, ConnectorSpec
from packages.contracts.tool import RiskLevel

ToolHandler = Callable[[dict[str, Any]], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class ConnectorToolDef:
    """Declarative tool definition produced by a connector for an account."""

    name: str
    description: str
    input_schema: dict[str, Any]
    risk: RiskLevel
    required_scopes: frozenset[str] = field(default_factory=frozenset)
    handler: ToolHandler | None = None
    is_read_only: bool = True


class Connector(ABC):
    """Abstract base class that every SaaS connector must implement."""

    @property
    @abstractmethod
    def spec(self) -> ConnectorSpec:
        """Return immutable connector specification and scope catalog."""

    @abstractmethod
    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build tool definitions bound to the given linked account."""

    @abstractmethod
    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify that the account's credentials and upstream API are healthy."""


__all__ = ["Connector", "ConnectorToolDef", "ToolHandler"]
