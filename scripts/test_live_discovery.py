#!/usr/bin/env python3
"""First live milestone: Python -> Tavily Search API -> real indexed
results -> parser -> DiscoveredJob (cross-query deduplicated) -> Discovery
Relevance Score -> sanitized saved fixture.

Tavily is the DEFAULT live provider (DISCOVERY_PROVIDER=tavily) and does
NOT require a paid Anthropic/LLM API key. Deliberately small: runs ONLY
the 8 queries in data/config/queries.yaml:first_live_test_query_ids,
targeting Jobinja/Jobvision, with search_depth="basic" and
MAX_SEARCH_RESULTS results per query. Does NOT trigger LLM extraction,
skill gap analysis, EXPANDED-tier queries, or any other downstream
processing — this script's only job is to validate the live discovery
path and report enough detail to decide which queries earn a permanent
place in the CORE set.

If neither TAVILY_API_KEY nor ANTHROPIC_API_KEY is set, exits cleanly with
a clear message (this is the expected state until a key is added — see
README.md "Live API status"). DISCOVERY_PROVIDER=anthropic switches to the
optional Anthropic Web Search path instead (unchanged from before).

Usage:
    python scripts/test_live_discovery.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.collection.anthropic_provider import AnthropicWebSearchDiscoveryProvider, LiveAPIKeyMissingError  # noqa: E402
from src.collection.base import QueryConfig  # noqa: E402
from src.collection.queries import load_first_live_test_queries  # noqa: E402
from src.collection.tavily_provider import build_tavily_search_params, merge_duplicate_jobs  # noqa: E402
from src.config.settings import REPO_ROOT, get_settings, load_queries_config  # noqa: E402
from src.extraction.pipeline import enrich_job  # noqa: E402
from src.models.job import DiscoveredJob  # noqa: E402
from src.scoring.relevance import score_discovery_relevance  # noqa: E402
from src.utils.cost_guard import BudgetExceededError, BudgetGuard  # noqa: E402


def _run_tavily(settings, guard: BudgetGuard) -> int:
    from src.collection.tavily_provider import parse_tavily_response

    queries = load_first_live_test_queries()
    print(f"Running LIVE Tavily discovery for {len(queries)} queries: {[q.text for q in queries]}")
    print(
        f"search_depth={settings.tavily_search_depth!r}, max_results={settings.max_search_results}, "
        f"domains=jobinja.ir,jobvision.ir"
    )
    print(f"Budget guard: max_web_search_uses={settings.max_web_search_uses}\n")

    from tavily import TavilyClient

    client = TavilyClient(api_key=settings.tavily_api_key)
    sources_cfg = load_queries_config()["sources"]
    source_for_domain = {s["domain"]: s["id"] for s in sources_cfg}

    per_query: list[dict] = []
    all_raw_jobs: list[DiscoveredJob] = []

    for query in queries:
        try:
            guard.check_can_web_search()
            params = build_tavily_search_params(query, max_results=settings.max_search_results, search_depth=settings.tavily_search_depth)
            response = client.search(**params)
        except BudgetExceededError as exc:
            print(f"BUDGET GUARD STOPPED THE RUN: {exc}")
            return 1
        except Exception as exc:  # noqa: BLE001 - top-level script boundary
            print(f"Tavily call failed for query {query.text!r}: {exc!r}")
            print(
                "This is the first real validation against the Tavily API — if the "
                "response shape differs from what src/collection/tavily_provider.py "
                "assumes, update parse_tavily_response() and its fixture accordingly."
            )
            return 1

        guard.record_web_search(requests=1, provider="tavily")
        parsed = parse_tavily_response(response, query, source_for_domain)
        all_raw_jobs.extend(parsed)

        jobinja_n = sum(1 for j in parsed if j.source == "jobinja")
        jobvision_n = sum(1 for j in parsed if j.source == "jobvision")
        other_n = len(parsed) - jobinja_n - jobvision_n
        per_query.append(
            {
                "query": query,
                "raw_results": parsed,
                "raw_count": len(parsed),
                "jobinja_count": jobinja_n,
                "jobvision_count": jobvision_n,
                "other_count": other_n,
            }
        )

        print(f"--- Query: {query.text!r} (id={query.id}) ---")
        print(f"  raw results: {len(parsed)}  (jobinja={jobinja_n}, jobvision={jobvision_n}, other={other_n})")
        for job in parsed:
            print(f"    [{job.source:<9}] {job.title[:60]:<60} {job.source_url}")
        print()

    unique_discovered = merge_duplicate_jobs(all_raw_jobs)
    enriched_jobs = [enrich_job(dj) for dj in unique_discovered]
    relevance_by_id = {j.id: score_discovery_relevance(j) for j in enriched_jobs}

    total_raw = sum(pq["raw_count"] for pq in per_query)
    duplicates_removed = total_raw - len(unique_discovered)
    relevant = [j for j in enriched_jobs if relevance_by_id[j.id].total >= 40]

    print("=" * 72)
    print("AGGREGATE RESULTS")
    print("=" * 72)
    print(f"Total queries executed:     {len(queries)}")
    print(f"Raw results (pre-dedup):    {total_raw}")
    print(f"Unique jobs after dedup:    {len(unique_discovered)}")
    print(f"Duplicates removed:         {duplicates_removed}")
    print(f"Relevant jobs (score>=40):  {len(relevant)}")
    print()
    print("Unique jobs — relevance score, completeness, matched queries:")
    for job in sorted(enriched_jobs, key=lambda j: relevance_by_id[j.id].total, reverse=True):
        rel = relevance_by_id[job.id]
        print(
            f"  [{rel.total:>5.1f}] {job.title[:45]:<45} completeness={job.completeness.value:<24} "
            f"queries={job.discovered_by_queries}"
        )

    print()
    print("=" * 72)
    print("QUERY EFFICIENCY ANALYSIS")
    print("=" * 72)
    url_to_job = {j.source_url: j for j in enriched_jobs}
    for pq in per_query:
        query: QueryConfig = pq["query"]
        contributing_jobs = [url_to_job[j.source_url] for j in pq["raw_results"] if j.source_url in url_to_job]
        unique_to_this_query = [j for j in contributing_jobs if j.discovered_by_queries == [query.text]]
        overlapping = [j for j in contributing_jobs if len(j.discovered_by_queries) > 1]
        avg_relevance = (
            sum(relevance_by_id[j.id].total for j in contributing_jobs) / len(contributing_jobs)
            if contributing_jobs
            else 0.0
        )
        recommendation = "KEEP" if unique_to_this_query or avg_relevance >= 55 else "MAYBE REMOVE / ROTATE"
        print(
            f"  {query.text!r:<45} unique={len(unique_to_this_query)}  overlap={len(overlapping)}  "
            f"avg_relevance={avg_relevance:5.1f}  -> {recommendation}"
        )

    cost = guard.cost_record.total_cost_usd
    print(f"\nTavily searches consumed (this run): {guard.web_searches_used}")
    print("Estimated USD cost: unavailable (Tavily free-tier credits are not a project-budget dollar cost)" if cost is None else f"Estimated cost: ${cost:.4f}")

    out_dir = REPO_ROOT / "data" / "live_captures"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"tavily_live_discovery_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "provider": "tavily",
                "queries": [q.id for q in queries],
                "search_depth": settings.tavily_search_depth,
                "max_results": settings.max_search_results,
                "total_raw_results": total_raw,
                "unique_jobs": len(unique_discovered),
                "duplicates_removed": duplicates_removed,
                "jobs": [json.loads(j.model_dump_json()) for j in enriched_jobs],
            },
            fh,
            indent=2,
            ensure_ascii=False,
        )
    print(f"\nSaved sanitized capture to: {out_path}")
    print("(data/live_captures/ is gitignored — copy/minimize into data/fixtures/ by hand after review.)")
    return 0


def _run_anthropic(settings, guard: BudgetGuard) -> int:
    queries = load_first_live_test_queries()
    print(f"Running LIVE discovery (Anthropic) for {len(queries)} quer(y/ies): {[q.text for q in queries]}")
    print(f"Budget guard: max_web_search_uses={settings.max_web_search_uses}, budget=${settings.project_api_budget_usd}")

    provider = AnthropicWebSearchDiscoveryProvider(settings, guard)
    try:
        result = provider.discover(queries)
    except LiveAPIKeyMissingError as exc:
        print(f"ERROR: {exc}")
        return 1
    except BudgetExceededError as exc:
        print(f"BUDGET GUARD STOPPED THE RUN: {exc}")
        return 1
    except Exception as exc:  # noqa: BLE001 - top-level script boundary
        print(f"Live discovery call failed: {exc!r}")
        return 1

    print(f"\nWeb searches performed: {result.web_searches_performed}")
    print(f"Jobs discovered: {len(result.jobs)}")
    scored = [(job, score_discovery_relevance(job)) for job in result.jobs]
    scored.sort(key=lambda pair: pair[1].total, reverse=True)
    for job, rel in scored[:10]:
        print(f"  [{rel.total:>5.1f}] {job.title[:60]:<60} {job.source_url}")

    out_dir = REPO_ROOT / "data" / "live_captures"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"anthropic_live_discovery_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(
            {"queries": [q.id for q in queries], "jobs": [json.loads(job.model_dump_json()) for job, _ in scored]},
            fh,
            indent=2,
            ensure_ascii=False,
        )
    print(f"\nSaved sanitized capture to: {out_path}")
    return 0


def main() -> int:
    settings = get_settings()
    provider_name = settings.discovery_provider

    if provider_name == "tavily" and not settings.has_tavily_key:
        print("=" * 72)
        print("LIVE DISCOVERY: SKIPPED")
        print("=" * 72)
        print(
            "TAVILY_API_KEY is not set, so live Tavily discovery cannot run. This is\n"
            "expected in offline/portfolio-review mode — the core product does not\n"
            "require any paid API to work (see README.md).\n\n"
            "To run the first live validation once you have a key:\n"
            "  1. Copy .env.example to .env and set TAVILY_API_KEY (free tier at tavily.com).\n"
            "  2. Re-run: python scripts/test_live_discovery.py\n\n"
            f"This will execute only the first-live-test query set "
            f"({len(load_first_live_test_queries())} queries) with "
            f"MAX_WEB_SEARCH_USES={settings.max_web_search_uses}."
        )
        return 0

    if provider_name == "anthropic" and not settings.has_live_api_key:
        print("=" * 72)
        print("LIVE DISCOVERY: SKIPPED")
        print("=" * 72)
        print(
            "DISCOVERY_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set.\n"
            "Set DISCOVERY_PROVIDER=tavily (default) with TAVILY_API_KEY instead, or\n"
            "set ANTHROPIC_API_KEY to use the optional Anthropic provider."
        )
        return 0

    guard = BudgetGuard(settings, run_id="live_test")
    if provider_name == "tavily":
        return _run_tavily(settings, guard)
    if provider_name == "anthropic":
        return _run_anthropic(settings, guard)

    print(f"Unknown DISCOVERY_PROVIDER: {provider_name!r} (expected tavily/anthropic)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
