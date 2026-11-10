"""The tool layer: `allowed_tools` is enforced here, not in a prompt."""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.agents.schemas import Brief
from app.llm.budget import ToolBudgetExceeded

ToolCallable = Callable[..., Awaitable[Any]]


class ToolNotAllowed(RuntimeError):
    """The brief did not allow this tool."""


@dataclass
class ToolBox:
    allowed: list[str]
    registry: Mapping[str, ToolCallable]
    max_calls: int = 0
    calls: int = 0
    _invoked: list[str] = field(default_factory=list, repr=False)

    async def call(self, name: str, **kwargs: Any) -> Any:
        if name not in self.allowed:
            raise ToolNotAllowed(f"Tool '{name}' is not allowed for this task.")
        tool = self.registry.get(name)
        if tool is None:
            raise ToolNotAllowed(f"Tool '{name}' is not registered.")
        if self.max_calls and self.calls >= self.max_calls:
            raise ToolBudgetExceeded
        self.calls += 1
        self._invoked.append(name)
        return await tool(**kwargs)

    @property
    def invoked(self) -> list[str]:
        return list(self._invoked)


def toolbox_for(brief: Brief, registry: Mapping[str, ToolCallable]) -> ToolBox:
    return ToolBox(
        allowed=list(brief.allowed_tools),
        registry=registry,
        max_calls=brief.budget.max_tool_calls,
    )
