"""Live discovery via the Tavily Search API — the DEFAULT live provider.

Tavily requires no Anthropic/paid-LLM access, has a generous free-credit
tier, and returns real extracted snippets (`content`) rather than an
opaque citation blob — a meaningfully better fit for this project's "no
paid LLM required" goal than the Anthropic Web Search tool (still
available, optional — see anthropic_provider.py).

Design constraints enforced here (see docs/data-sources.md):
  - `search_depth="basic"` by default — never "advanced" (more expensive).
  - No generated answers (`include_answer=False`).
  - No raw full-page extraction (`include_raw_content=False`) — that's a
    separate, deliberately-not-yet-built enrichment step.
  - `max_results` configurable (MAX_SEARCH_RESULTS, default 5).
  - Every call goes through the shared BudgetGuard (search-count limiting;
    Tavily's free-tier credits aren't a project-budget USD cost, so no
    dollar estimate is fabricated — see src/utils/cost_guard.py).
  - Cross-query deduplication happens INSIDE discover(): the same URL
    found by two different queries becomes one DiscoveredJob with both
    query texts recorded in `discovered_by_queries`, never two jobs.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

from src.collection.base import DiscoveryProvider, DiscoveryResult, QueryConfig
from src.config.settings import Settings, load_queries_config
from src.models.enums import ActivityStatus, DiscoveryMethod
from src.models.job import DiscoveredJob
from src.utils.cost_guard import BudgetGuard


class TavilyAPIKeyMissingError(RuntimeError):
    pass


def _target_domains(query: QueryConfig) -> list[str]:
    sources_cfg = load_queries_config()["sources"]
    domain_by_id = {s["id"]: s["domain"] for s in sources_cfg}
    return [domain_by_id[s] for s in query.target_sources if s in domain_by_id]


def _stable_job_id(url: str) -> str:
    """Deterministic id derived from the URL (not Python's randomized
    string hash) — the SAME url always produces the SAME id, which is
    exactly what makes cross-query/cross-run dedup by id trivial.
    """
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    return f"tavily_{digest}"


def _normalize_url(url: str) -> str:
    """Light URL normalization for dedup matching only (not for display):
    strips a trailing slash and any #fragment. Query strings are kept —
    some listing sites encode the job id there.
    """
    url = url.split("#", 1)[0]
    if url.endswith("/"):
        url = url[:-1]
    return url


def build_tavily_search_params(query: QueryConfig, max_results: int, search_depth: str = "basic") -> dict[str, Any]:
    """Pure builder for the kwargs passed to TavilyClient.search()."""
    params: dict[str, Any] = {
        "query": query.text,
        "search_depth": search_depth,
        "max_results": max_results,
        "include_answer": False,  # never request a generated answer
        "include_raw_content": False,  # no expensive full-page extraction yet
    }
    domains = _target_domains(query)
    if domains:
        params["include_domains"] = domains
    return params


def parse_tavily_response(response: dict, query: QueryConfig, source_for_domain: dict[str, str]) -> list[DiscoveredJob]:
    """Pure, network-free parser: raw Tavily response dict -> DiscoveredJobs.

    Tavily's documented `search()` response shape: {"query": ..., "answer":
    None, "results": [{"title", "url", "content", "score", "raw_content",
    "published_date"?}], "response_time": ...}. Kept separate from the live
    call so it's fully unit-testable offline (see
    data/fixtures/tavily_search_response_sample.json and
    tests/test_tavily_provider_parser.py).
    """
    now = datetime.now(timezone.utc)
    jobs: list[DiscoveredJob] = []

    for result in response.get("results", []) or []:
        url = (result.get("url") or "").strip()
        title = (result.get("title") or "").strip()
        if not url or not title:
            continue

        source_id = "unknown"
        for domain_substr, sid in source_for_domain.items():
            if domain_substr in url:
                source_id = sid
                break

        published_at = None
        raw_published = result.get("published_date")
        if raw_published:
            try:
                published_at = datetime.fromisoformat(raw_published.replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                published_at = None

        jobs.append(
            DiscoveredJob(
                id=_stable_job_id(_normalize_url(url)),
                source=source_id,
                source_job_id=None,
                source_url=url,
                title=title,
                snippet=(result.get("content") or "").strip(),
                discovery_method=DiscoveryMethod.WEB_SEARCH,
                discovery_query=query.text,
                discovered_by_queries=[query.text],
                discovered_at=now,
                first_seen_at=now,
                last_seen_at=now,
                published_at=published_at,
                activity_status=ActivityStatus.UNKNOWN,
                search_metadata={
                    "provider": "tavily",
                    "query_id": query.id,
                    "tavily_score": result.get("score"),
                },
            )
        )

    return jobs


def merge_duplicate_jobs(jobs: list[DiscoveredJob]) -> list[DiscoveredJob]:
    """Cross-query dedup: jobs sharing a normalized source_url collapse into
    one DiscoveredJob (the first occurrence, order-preserving) with merged
    `discovered_by_queries` provenance — never counted as separate jobs.

    A pure function (no client calls) so it can be reused by both
    TavilyDiscoveryProvider.discover() and scripts/test_live_discovery.py's
    per-query reporting without spending extra Tavily credits re-querying.
    """
    merged: dict[str, DiscoveredJob] = {}
    for job in jobs:
        key = _normalize_url(job.source_url)
        existing = merged.get(key)
        if existing is None:
            merged[key] = job
            continue
        for q_text in job.discovered_by_queries:
            if q_text not in existing.discovered_by_queries:
                existing.discovered_by_queries.append(q_text)
        existing.last_seen_at = job.last_seen_at
        if not existing.snippet and job.snippet:
            existing.snippet = job.snippet
    return list(merged.values())


class TavilyDiscoveryProvider(DiscoveryProvider):
    mode = "live"
    provider_name = "tavily"

    def __init__(self, settings: Settings, budget_guard: BudgetGuard):
        if not settings.has_tavily_key:
            raise TavilyAPIKeyMissingError(
                "TAVILY_API_KEY is not set. Live discovery is unavailable — "
                "use DISCOVERY_MODE=fixture or DISCOVERY_MODE=mock instead."
            )
        self.settings = settings
        self.budget_guard = budget_guard

    def _client(self):
        from tavily import TavilyClient  # imported lazily so offline modes never require it

        return TavilyClient(api_key=self.settings.tavily_api_key)

    def discover(self, queries: list[QueryConfig]) -> DiscoveryResult:
        sources_cfg = load_queries_config()["sources"]
        source_for_domain = {s["domain"]: s["id"] for s in sources_cfg}

        client = self._client()
        all_jobs: list[DiscoveredJob] = []
        queries_executed: list[str] = []
        usages = []

        for query in queries:
            self.budget_guard.check_can_web_search()
            params = build_tavily_search_params(query, max_results=self.settings.max_search_results, search_depth=self.settings.tavily_search_depth)

            response = client.search(**params)
            response_dict = response if isinstance(response, dict) else dict(response)

            all_jobs.extend(parse_tavily_response(response_dict, query, source_for_domain))
            queries_executed.append(query.id)
            usage = self.budget_guard.record_web_search(requests=1, provider="tavily")
            usages.append(usage)

        return DiscoveryResult(
            jobs=merge_duplicate_jobs(all_jobs),
            queries_executed=queries_executed,
            web_searches_performed=len(queries_executed),
            usages=usages,
            notes="LIVE mode (Tavily) — real Tavily Search API calls were performed.",
        )
