"""Per-job call budgets. Hitting one stops the run instead of spending without bound."""

from dataclasses import dataclass


class ModelBudgetExceeded(RuntimeError):
    """The job used its `AI_MAX_MODEL_CALLS_PER_JOB` allowance. T-026 maps this to `blocked`."""


class ToolBudgetExceeded(RuntimeError):
    """The job used its `AI_MAX_TOOL_CALLS_PER_JOB` allowance."""


@dataclass
class CallBudget:
    max_model_calls: int
    max_tool_calls: int = 0
    model_calls: int = 0
    tool_calls: int = 0

    def spend_model_call(self) -> None:
        if self.model_calls >= self.max_model_calls:
            raise ModelBudgetExceeded
        self.model_calls += 1

    def spend_tool_call(self) -> None:
        if self.tool_calls >= self.max_tool_calls:
            raise ToolBudgetExceeded
        self.tool_calls += 1
