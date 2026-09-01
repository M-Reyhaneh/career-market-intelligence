from __future__ import annotations

import pytest

from src.config.settings import Settings
from src.utils.cost_guard import BudgetExceededError, BudgetGuard


def _settings(**overrides) -> Settings:
    defaults = dict(
        anthropic_api_key="test-key",
        project_api_budget_usd=3.0,
        max_web_search_uses=3,
        max_llm_calls_per_run=6,
        max_jobs_for_llm_extraction=6,
    )
    defaults.update(overrides)
    return Settings(**defaults)


def test_web_search_within_limit_succeeds():
    guard = BudgetGuard(_settings(), run_id="r1")
    usage = guard.record_web_search()
    assert usage.web_search_requests == 1
    assert guard.web_searches_used == 1


def test_web_search_over_max_uses_raises():
    guard = BudgetGuard(_settings(max_web_search_uses=1), run_id="r2")
    guard.record_web_search()
    with pytest.raises(BudgetExceededError):
        guard.record_web_search()


def test_llm_call_over_max_calls_raises():
    guard = BudgetGuard(_settings(max_llm_calls_per_run=1), run_id="r3")
    guard.record_llm_call(input_tokens=100, output_tokens=50)
    with pytest.raises(BudgetExceededError):
        guard.record_llm_call(input_tokens=100, output_tokens=50)


def test_budget_exceeded_raises_before_further_spend():
    guard = BudgetGuard(_settings(project_api_budget_usd=0.001, max_llm_calls_per_run=10), run_id="r4")
    with pytest.raises(BudgetExceededError):
        guard.record_llm_call(input_tokens=1_000_000, output_tokens=1_000_000)


def test_cap_jobs_for_llm_extraction_respects_limit():
    guard = BudgetGuard(_settings(max_jobs_for_llm_extraction=2), run_id="r5")
    capped = guard.cap_jobs_for_llm_extraction(["a", "b", "c", "d"])
    assert capped == ["a", "b"]


def test_cost_unavailable_when_no_token_counts_given():
    guard = BudgetGuard(_settings(), run_id="r6")
    usage = guard.record_llm_call(input_tokens=None, output_tokens=None)
    assert usage.estimated_token_cost_usd is None
    assert guard.cost_record.total_cost_usd is None
