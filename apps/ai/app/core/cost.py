"""The environment price table. 0 (or a missing value) means "unknown" — cost 0, never an error."""

from dataclasses import dataclass
from decimal import Decimal

from app.core.config import Settings, get_settings
from app.llm.registry import Role

_MILLION = Decimal(1_000_000)
_ZERO = Decimal("0")
_SIX_PLACES = Decimal("0.000001")


@dataclass(frozen=True)
class Price:
    input_per_mtok: Decimal
    output_per_mtok: Decimal


def _money(value: float | int | str | None) -> Decimal:
    return Decimal(str(value or 0))


def price_for(role: Role, settings: Settings | None = None) -> Price:
    """Manager roles use the manager price; worker, worker_fast and judge use the worker price.

    There is no separate judge price in the environment; a custom judge is priced at the worker
    rate (it is normally the worker's fast model anyway).
    """
    settings = settings or get_settings()
    if role == "manager":
        return Price(
            input_per_mtok=_money(settings.ai_manager_input_cost_per_mtok),
            output_per_mtok=_money(settings.ai_manager_output_cost_per_mtok),
        )
    return Price(
        input_per_mtok=_money(settings.ai_worker_input_cost_per_mtok),
        output_per_mtok=_money(settings.ai_worker_output_cost_per_mtok),
    )


def estimate_cost(
    role: Role,
    input_tokens: int,
    output_tokens: int,
    settings: Settings | None = None,
) -> Decimal:
    price = price_for(role, settings)
    cost = (Decimal(max(0, input_tokens)) / _MILLION) * price.input_per_mtok + (
        Decimal(max(0, output_tokens)) / _MILLION
    ) * price.output_per_mtok
    if cost <= _ZERO:
        return _ZERO
    return cost.quantize(_SIX_PLACES)
