"""Live discovery via the Anthropic API's Web Search tool.

STATUS: implemented but NOT YET VALIDATED against a real API response — no
ANTHROPIC_API_KEY has been available during development (see README.md and
scripts/test_live_discovery.py). The parser (`parse_web_search_response`)
is written against Anthropic's *documented* web-search tool-result shape
and is unit-tested against a hand-built fixture that mirrors that
documented shape (data/fixtures/anthropic_web_search_response_sample.json).
Any assumption about the exact response shape is called out inline below
and should be re-verified the first time a real key is used.

This provider enforces the project's cost guard (src/utils/cost_guard.py)
on every call — it will refuse to exceed MAX_WEB_SEARCH_USES or
PROJECT_API_BUDGET_USD rather than silently spending more.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from src.collection.base import DiscoveryProvider, DiscoveryResult, QueryConfig
from src.config.settings import Settings, load_queries_config
from src.models.enums import ActivityStatus, DiscoveryMethod
from src.models.job import DiscoveredJob
from src.utils.cost_guard import BudgetGuard


class LiveAPIKeyMissingError(RuntimeError):
    pass


def _target_domains(query: QueryConfig) -> list[str]:
    sources_cfg = load_queries_config()["sources"]
    domain_by_id = {s["id"]: s["domain"] for s in sources_cfg}
    return [domain_by_id[s] for s in query.target_sources if s in domain_by_id]


def build_web_search_tool(query: QueryConfig, max_uses: int) -> dict:
    """Anthropic Web Search tool definition.

    ASSUMPTION (unvalidated): tool type "web_search_20250305", optional
    `allowed_domains` for source targeting, `max_uses` to cap searches per
    request. Confirm against current Anthropic docs on first live run.
    """
    tool: dict[str, Any] = {
        "type": "web_search_20250305",
        "name": "web_search",
        "max_uses": max_uses,
    }
    domains = _target_domains(query)
    if domains:
        tool["allowed_domains"] = domains
    return tool


def parse_web_search_response(response: dict, query: QueryConfig, source_for_domain: dict[str, str]) -> tuple[list[DiscoveredJob], int]:
    """Pure, network-free parser: raw Anthropic response dict -> DiscoveredJobs.

    `source_for_domain` maps a domain substring (e.g. "jobinja.ir") to our
    internal source id ("jobinja"), so results can be tied back to a
    JobSource without re-deriving that mapping here.

    Returns (jobs, web_search_requests_performed). Kept separate from the
    live call itself so it is fully unit-testable offline.
    """
    now = datetime.now(timezone.utc)
    jobs: list[DiscoveredJob] = []
    search_count = 0

    for block in response.get("content", []):
        if block.get("type") == "server_tool_use" and block.get("name") == "web_search":
            search_count += 1
            continue

        if block.get("type") != "web_search_tool_result":
            continue

        content = block.get("content", [])
        if isinstance(content, dict) and content.get("type") == "web_search_tool_result_error":
            continue

        for result in content if isinstance(content, list) else []:
            if result.get("type") != "web_search_result":
                continue
            url = result.get("url", "")
            title = result.get("title", "")
            if not url or not title:
                continue

            source_id = "unknown"
            for domain_substr, sid in source_for_domain.items():
                if domain_substr in url:
                    source_id = sid
                    break

            job_id = f"live_{abs(hash(url)) % 10_000_000}"
            # NOTE: web_search_result items carry an opaque `encrypted_content`
            # field (for citation use, not human-readable) rather than a
            # plain-text snippet — so `snippet` starts empty here and this
            # job is discovery_only until a later enrichment step fetches
            # real text. Confirm this against a real response on first live run.
            jobs.append(
                DiscoveredJob(
                    id=job_id,
                    source=source_id,
                    source_job_id=None,
                    source_url=url,
                    title=title,
                    snippet="",
                    discovery_method=DiscoveryMethod.WEB_SEARCH,
                    discovery_query=query.text,
                    discovered_at=now,
                    first_seen_at=now,
                    last_seen_at=now,
                    activity_status=ActivityStatus.UNKNOWN,
                    search_metadata={"query_id": query.id, "page_age": result.get("page_age")},
                )
            )

    return jobs, search_count


class AnthropicWebSearchDiscoveryProvider(DiscoveryProvider):
    mode = "live"

    def __init__(self, settings: Settings, budget_guard: BudgetGuard):
        if not settings.has_live_api_key:
            raise LiveAPIKeyMissingError(
                "ANTHROPIC_API_KEY is not set. Live discovery is unavailable — "
                "use DISCOVERY_MODE=fixture or DISCOVERY_MODE=mock instead."
            )
        self.settings = settings
        self.budget_guard = budget_guard

    def _client(self):
        import anthropic  # imported lazily so offline modes never require it

        return anthropic.Anthropic(api_key=self.settings.anthropic_api_key)

    def discover(self, queries: list[QueryConfig]) -> DiscoveryResult:
        sources_cfg = load_queries_config()["sources"]
        source_for_domain = {s["domain"]: s["id"] for s in sources_cfg}

        client = self._client()
        all_jobs: list[DiscoveredJob] = []
        queries_executed: list[str] = []
        total_searches = 0
        usages = []

        for query in queries:
            self.budget_guard.check_can_web_search()
            tool = build_web_search_tool(query, max_uses=1)

            response = client.messages.create(
                model=self.settings.anthropic_model,
                max_tokens=1024,
                tools=[tool],
                messages=[{"role": "user", "content": f"Find current job postings for: {query.text}"}],
            )
            response_dict = response.model_dump() if hasattr(response, "model_dump") else dict(response)

            jobs, search_count = parse_web_search_response(response_dict, query, source_for_domain)
            all_jobs.extend(jobs)
            queries_executed.append(query.id)
            total_searches += max(search_count, 1)

            usage = self.budget_guard.record_web_search(requests=max(search_count, 1), provider="anthropic")
            usages.append(usage)

        return DiscoveryResult(
            jobs=all_jobs,
            queries_executed=queries_executed,
            web_searches_performed=total_searches,
            usages=usages,
            notes="LIVE mode — real Anthropic Web Search calls were performed and billed.",
        )
