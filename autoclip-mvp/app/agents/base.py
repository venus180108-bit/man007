from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..config import Settings
from ..storage import JsonStore


@dataclass(slots=True)
class AgentContext:
    project: dict[str, Any]
    task: dict[str, Any]
    run_config: dict[str, Any]
    settings: Settings
    store: JsonStore
    services: dict[str, Any]


class BaseAgent:
    name = "base"

    def run(self, context: AgentContext) -> dict[str, Any]:  # pragma: no cover - interface
        raise NotImplementedError
