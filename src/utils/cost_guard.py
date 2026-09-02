"""Budget guard for paid Anthropic API usage.

Hard product constraint: total intended spend for this project is
approximately $3 (PROJECT_API_BUDGET_USD). This module is the single place
that enforces MAX_WEB_SEARCH_USES / MAX_LLM_CALLS_PER_RUN /
MAX_JOBS_FOR_LLM_EXTRACTION and stops work before it would exceed budget —
nothing in src/collection or src/extraction should perform a paid call
without going through it first.

Cost estimates below are planning approximations for budget-guard math,
not an authoritative Anthropic price list — see docs/decisions.md.
"""
from __future__ import annotations

from src.config.settings import Settings
from src.models.run import APIUsage, CostRecord

# Planning estimates only (USD). Update if Anthropic's published pricing
# changes materially; the guard is intentionally conservative.
ESTIMATED_WEB_SEARCH_COST_PER_USE = 0.01
ESTIMATED_INPUT_TOKEN_COST_PER_MTOK = 3.00
ESTIMATED_OUTPUT_TOKEN_COST_PER_MTOK = 15.00


class BudgetExceededError(RuntimeError):
    pass


class BudgetGuard:
    """Tracks usage for one run and refuses calls that would breach limits."""

    def __init__(self, settings: Settings, run_id: str):
        self.settings = settings
        self.cost_record = CostRecord(run_id=run_id, budget_usd=settings.project_api_budget_usd)
        self.web_searches_used = 0
        self.llm_calls_used = 0

    def check_can_web_search(self) -> None:
        if self.web_searches_used >= self.settings.max_web_search_uses:
            raise BudgetExceededError(
                f"MAX_WEB_SEARCH_USES ({self.settings.max_web_search_uses}) reached for this run."
            )

    def record_web_search(self, requests: int = 1, provider: str = "anthropic") -> APIUsage:
        """Records `requests` live searches performed by `provider`.

        Only "anthropic" carries a USD cost estimate (planning
        approximation — see module docstring). Other providers (e.g.
        "tavily", whose free-tier credits are not a project-budget dollar
        cost) record the search count for reporting/rate-limiting but
        leave `estimated_search_cost_usd` unavailable (None) rather than
        fabricate a number — see docs/decisions.md.
        """
        self.check_can_web_search()
        self.web_searches_used += requests
        search_cost = round(requests * ESTIMATED_WEB_SEARCH_COST_PER_USE, 6) if provider == "anthropic" else None
        usage = APIUsage(
            call_type=f"{provider}_search",
            web_search_requests=requests,
            estimated_search_cost_usd=search_cost,
        )
        self.cost_record.usages.append(usage)
        self._check_budget()
        return usage

    def check_can_llm_call(self) -> None:
        if self.llm_calls_used >= self.settings.max_llm_calls_per_run:
            raise BudgetExceededError(
                f"MAX_LLM_CALLS_PER_RUN ({self.settings.max_llm_calls_per_run}) reached for this run."
            )

    def record_llm_call(self, input_tokens: int | None, output_tokens: int | None) -> APIUsage:
        self.check_can_llm_call()
        self.llm_calls_used += 1
        token_cost = None
        if input_tokens is not None and output_tokens is not None:
            token_cost = round(
                (input_tokens / 1_000_000) * ESTIMATED_INPUT_TOKEN_COST_PER_MTOK
                + (output_tokens / 1_000_000) * ESTIMATED_OUTPUT_TOKEN_COST_PER_MTOK,
                6,
            )
        usage = APIUsage(
            call_type="llm_extraction",
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_token_cost_usd=token_cost,
        )
        self.cost_record.usages.append(usage)
        self._check_budget()
        return usage

    def _check_budget(self) -> None:
        remaining = self.cost_record.remaining_budget_usd
        if remaining is not None and remaining < 0:
            raise BudgetExceededError(
                f"Estimated spend exceeded PROJECT_API_BUDGET_USD ({self.settings.project_api_budget_usd})."
            )

    def cap_jobs_for_llm_extraction(self, job_ids: list[str]) -> list[str]:
        return job_ids[: self.settings.max_jobs_for_llm_extraction]
