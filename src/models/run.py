from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class APIUsage(BaseModel):
    """Cost-relevant usage for a single provider call. All fields are
    optional/nullable — in fixture mode token usage is genuinely
    unavailable and must be reported as such, never invented.
    """

    call_type: str  # web_search / llm_extraction
    web_search_requests: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    estimated_search_cost_usd: float | None = None
    estimated_token_cost_usd: float | None = None

    @property
    def estimated_total_cost_usd(self) -> float | None:
        parts = [c for c in (self.estimated_search_cost_usd, self.estimated_token_cost_usd) if c is not None]
        if not parts:
            return None
        return round(sum(parts), 6)


class CostRecord(BaseModel):
    """Running total for budget-guard enforcement (src/utils/cost_guard.py)."""

    run_id: str
    usages: list[APIUsage] = Field(default_factory=list)
    budget_usd: float

    @property
    def total_cost_usd(self) -> float | None:
        if not self.usages:
            return 0.0
        costs = [u.estimated_total_cost_usd for u in self.usages]
        known = [c for c in costs if c is not None]
        if not known:
            return None
        return round(sum(known), 6)

    @property
    def remaining_budget_usd(self) -> float | None:
        total = self.total_cost_usd
        if total is None:
            return None
        return round(self.budget_usd - total, 6)


class DiscoveryRun(BaseModel):
    id: str
    mode: str  # fixture / mock / live
    started_at: datetime = Field(default_factory=_utcnow)
    finished_at: datetime | None = None
    queries_executed: list[str] = Field(default_factory=list)
    web_searches_performed: int = 0
    jobs_discovered: int = 0
    relevant_jobs: int = 0
    llm_processed_jobs: int = 0
    cost: CostRecord | None = None
    notes: str = ""

    def summary_line(self) -> str:
        cost_str = "unavailable"
        if self.cost is not None:
            total = self.cost.total_cost_usd
            cost_str = f"${total:.4f}" if total is not None else "unavailable"
        return (
            f"Discovery Run [{self.mode}] — queries: {len(self.queries_executed)}, "
            f"web searches: {self.web_searches_performed}, jobs discovered: {self.jobs_discovered}, "
            f"relevant: {self.relevant_jobs}, LLM-processed: {self.llm_processed_jobs}, "
            f"estimated cost: {cost_str}"
        )
