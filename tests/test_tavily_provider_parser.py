from __future__ import annotations

import json

import pytest

from src.collection.base import QueryConfig
from src.collection.tavily_provider import (
    TavilyAPIKeyMissingError,
    TavilyDiscoveryProvider,
    build_tavily_search_params,
    parse_tavily_response,
)
from src.config.settings import REPO_ROOT, Settings
from src.utils.cost_guard import BudgetGuard


def _load_fixture() -> dict:
    path = REPO_ROOT / "data" / "fixtures" / "tavily_search_response_sample.json"
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)["responses"]


def _query(id_: str, text: str, sources: list[str] | None = None) -> QueryConfig:
    return QueryConfig(id=id_, career_family="ai_engineering", language="mixed", text=text, target_sources=sources or ["jobinja", "jobvision"])


SOURCE_FOR_DOMAIN = {"jobinja.ir": "jobinja", "jobvision.ir": "jobvision"}


# --- parser -----------------------------------------------------------------


def test_parses_jobs_from_documented_response_shape():
    responses = _load_fixture()
    query = _query("ai_specialist_fa", "متخصص هوش مصنوعی")
    jobs = parse_tavily_response(responses["ai_specialist_fa"], query, SOURCE_FOR_DOMAIN)

    assert len(jobs) == 2
    assert {j.source for j in jobs} == {"jobinja", "jobvision"}
    assert all(j.snippet for j in jobs)  # Tavily gives real content, unlike Anthropic's opaque blob
    assert all(j.discovery_query == "متخصص هوش مصنوعی" for j in jobs)
    assert all(j.discovered_by_queries == ["متخصص هوش مصنوعی"] for j in jobs)


def test_unknown_domain_maps_to_unknown_source():
    responses = _load_fixture()
    query = _query("ai_engineer_en", "AI Engineer")
    jobs = parse_tavily_response(responses["ai_engineer_en"], query, SOURCE_FOR_DOMAIN)
    news_job = next(j for j in jobs if "news" in j.source_url)
    assert news_job.source == "unknown"


def test_missing_title_or_url_is_skipped():
    response = {"results": [{"title": "", "url": "https://jobinja.ir/x"}, {"title": "OK", "url": ""}]}
    query = _query("q1", "test")
    jobs = parse_tavily_response(response, query, SOURCE_FOR_DOMAIN)
    assert jobs == []


def test_parser_is_pure_and_deterministic():
    responses = _load_fixture()
    query = _query("ai_specialist_fa", "متخصص هوش مصنوعی")
    jobs_a = parse_tavily_response(responses["ai_specialist_fa"], query, SOURCE_FOR_DOMAIN)
    jobs_b = parse_tavily_response(responses["ai_specialist_fa"], query, SOURCE_FOR_DOMAIN)
    assert [j.id for j in jobs_a] == [j.id for j in jobs_b]  # stable hash-based id, not Python's randomized hash()


def test_stable_id_same_across_two_different_query_parses():
    # Same URL appears in both fixture responses (jobvision.ir/jobs/view/70099) —
    # parsing it from EITHER response must produce the SAME job id, which is
    # what makes provider-level cross-query dedup by id/url trivial.
    responses = _load_fixture()
    jobs_a = parse_tavily_response(responses["ai_specialist_fa"], _query("ai_specialist_fa", "متخصص هوش مصنوعی"), SOURCE_FOR_DOMAIN)
    jobs_b = parse_tavily_response(responses["ai_engineer_en"], _query("ai_engineer_en", "AI Engineer"), SOURCE_FOR_DOMAIN)
    id_a = next(j.id for j in jobs_a if "70099" in j.source_url)
    id_b = next(j.id for j in jobs_b if "70099" in j.source_url)
    assert id_a == id_b


# --- request params -----------------------------------------------------


def test_search_params_never_request_answers_or_raw_content():
    query = _query("q1", "Data Scientist", sources=["jobinja"])
    params = build_tavily_search_params(query, max_results=5)
    assert params["include_answer"] is False
    assert params["include_raw_content"] is False
    assert params["search_depth"] == "basic"
    assert params["max_results"] == 5
    assert params["include_domains"] == ["jobinja.ir"]


def test_search_params_respect_configured_max_results():
    query = _query("q1", "Data Scientist")
    params = build_tavily_search_params(query, max_results=3, search_depth="basic")
    assert params["max_results"] == 3


# --- provider: cross-query dedup + budget guard --------------------------


class _FakeTavilyClient:
    def __init__(self, responses_by_query_id: dict[str, dict]):
        self._responses = responses_by_query_id
        self.calls: list[dict] = []

    def search(self, **kwargs):
        self.calls.append(kwargs)
        query_text = kwargs["query"]
        for resp in self._responses.values():
            if resp["query"] == query_text:
                return resp
        return {"results": []}


def _settings_with_tavily_key() -> Settings:
    return Settings(tavily_api_key="test-tavily-key", max_web_search_uses=10, project_api_budget_usd=3.0)


def test_provider_deduplicates_same_url_across_queries():
    responses = _load_fixture()
    settings = _settings_with_tavily_key()
    guard = BudgetGuard(settings, run_id="t1")
    provider = TavilyDiscoveryProvider(settings, guard)
    provider._client = lambda: _FakeTavilyClient(responses)  # inject fake, no network

    q1 = _query("ai_specialist_fa", "متخصص هوش مصنوعی")
    q2 = _query("ai_engineer_en", "AI Engineer")
    result = provider.discover([q1, q2])

    # Fixture has 2 + 3 = 5 raw results, but one URL (jobvision 70099) repeats
    # across both queries -> 4 unique underlying jobs, never 5.
    assert len(result.jobs) == 4
    assert result.web_searches_performed == 2
    assert result.queries_executed == ["ai_specialist_fa", "ai_engineer_en"]

    merged = next(j for j in result.jobs if "70099" in j.source_url)
    assert set(merged.discovered_by_queries) == {"متخصص هوش مصنوعی", "AI Engineer"}


def test_provider_raises_when_no_key():
    settings = Settings(tavily_api_key="")
    guard = BudgetGuard(settings, run_id="t2")
    with pytest.raises(TavilyAPIKeyMissingError):
        TavilyDiscoveryProvider(settings, guard)


def test_provider_records_search_count_not_result_count():
    responses = _load_fixture()
    settings = _settings_with_tavily_key()
    guard = BudgetGuard(settings, run_id="t3")
    provider = TavilyDiscoveryProvider(settings, guard)
    provider._client = lambda: _FakeTavilyClient(responses)

    provider.discover([_query("ai_specialist_fa", "متخصص هوش مصنوعی"), _query("ai_engineer_en", "AI Engineer")])

    assert guard.web_searches_used == 2
    # Tavily cost is credit-based, not a fabricated USD estimate.
    assert all(u.estimated_search_cost_usd is None for u in guard.cost_record.usages)
