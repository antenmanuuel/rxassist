"""Track what model calls cost, and stop before a monthly limit is passed."""

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from rxassist_core.models import ModelCall

# Any fixed number. Only one call at a time may compare the total with the limit.
_LOCK = 7_290_116

MILLION = Decimal(1_000_000)


@dataclass(frozen=True)
class Price:
    """US dollars for a million tokens."""

    input: Decimal
    output: Decimal

    def cost(self, input_tokens: int, output_tokens: int) -> Decimal:
        return (self.input * input_tokens + self.output * output_tokens) / MILLION


# Only models in this table can run. Prices are for paid use without caching:
# - platform.claude.com/docs/en/about-claude/pricing, read on 2026-12-21
# - developers.openai.com/api/docs/pricing, read on 2026-12-22
# - ai.google.dev/gemini-api/docs/pricing, read on 2026-12-22
# Some cost more for prompts above 100,000 tokens or more, which these never reach.
PRICES = {
    "claude-opus-5-6": Price(Decimal(4), Decimal(20)),
    "claude-sonnet-5-6": Price(Decimal(2), Decimal(10)),
    "claude-haiku-5-5": Price(Decimal("0.10"), Decimal("0.50")),
    "gpt-6.3-astra": Price(Decimal(8), Decimal(40)),
    "gpt-6.2-sol": Price(Decimal(2), Decimal(10)),
    "gpt-6-luna": Price(Decimal("0.10"), Decimal("0.50")),
    "gemini-4-carbon": Price(Decimal(4), Decimal(20)),
    # From 2027-01-01. Half as much before, so until then the ledger counts too much.
    "gemini-3.8-flash": Price(Decimal("1.50"), Decimal("7.50")),
    "gemini-3.5-flash-lite": Price(Decimal("0.30"), Decimal("2.50")),
}


def price_of(model: str) -> Price:
    """A model without a known price must not run."""
    if model not in PRICES:
        raise ValueError(f"RXASSIST_ANSWER_MODEL can be {', '.join(PRICES)}, not {model}.")
    return PRICES[model]


class SpendingLimitError(Exception):
    """The next call could pass the monthly limit."""


class SpendingLedger:
    def __init__(self, engine: AsyncEngine, monthly_limit: Decimal) -> None:
        self._engine = engine
        self._monthly_limit = monthly_limit

    async def reserve(self, purpose: str, model: str, highest_cost: Decimal) -> int:
        """Record the highest possible cost before a call, so that no call can pass the limit.

        A call that never reports back, such as one that was stopped, keeps this cost.
        """
        async with AsyncSession(self._engine) as session, session.begin():
            await session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _LOCK})
            spent = await self._spent(session)
            if spent + highest_cost > self._monthly_limit:
                raise SpendingLimitError(
                    f"${spent:.2f} of ${self._monthly_limit:.2f} is used this month."
                )
            call = ModelCall(purpose=purpose, model=model, cost_usd=highest_cost)
            session.add(call)
            await session.flush()
            return call.id

    async def settle(
        self,
        call_id: int,
        *,
        outcome: str,
        input_tokens: int,
        output_tokens: int,
        cost: Decimal,
        duration_ms: int,
    ) -> None:
        """Replace the highest possible cost with the real one."""
        async with AsyncSession(self._engine) as session, session.begin():
            await session.execute(
                update(ModelCall)
                .where(ModelCall.id == call_id)
                .values(
                    outcome=outcome,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cost_usd=cost,
                    duration_ms=duration_ms,
                )
            )

    async def spent_this_month(self) -> Decimal:
        async with AsyncSession(self._engine) as session:
            return await self._spent(session)

    async def _spent(self, session: AsyncSession) -> Decimal:
        month = func.date_trunc("month", func.now(), "UTC")
        total = await session.scalar(
            select(func.sum(ModelCall.cost_usd)).where(ModelCall.started_at >= month)
        )
        return total or Decimal(0)
