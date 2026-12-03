"""Allowlisted internal tool registry for the AI Producer Agent.

Arbitrary shell execution is strictly forbidden. Every tool declares its permission category.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class ToolDef:
    name: str
    description: str
    permission: str  # "read_only" | "compute_local" | "modify_project" | "external"
    fn: Callable[[dict[str, Any]], dict[str, Any]]


class AIToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDef] = {}

    def register(self, tool: ToolDef) -> None:
        self._tools[tool.name] = tool

    def list(self) -> list[dict[str, str]]:
        return [
            {"name": t.name, "description": t.description, "permission": t.permission}
            for t in self._tools.values()
        ]

    def execute(self, name: str, args: dict[str, Any], allowed_permissions: set[str]) -> dict[str, Any]:
        if name not in self._tools:
            raise KeyError(f"Tool not in allowlist: {name}")
        t = self._tools[name]
        if t.permission not in allowed_permissions:
            raise PermissionError(
                f"Tool '{name}' requires permission '{t.permission}', not granted in current mode."
            )
        return t.fn(args)
