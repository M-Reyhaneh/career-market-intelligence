#!/usr/bin/env python3
"""First live milestone: Python -> Anthropic API -> Web Search -> real
indexed results -> parser -> DiscoveredJob -> Discovery Relevance Score ->
sanitized saved fixture.

Deliberately small: runs ONLY the 2-3 queries in
data/config/queries.yaml:first_live_test_query_ids (Data Scientist, AI
Engineer/Specialist, Data Analyst), targeting Jobinja/Jobvision, with
MAX_WEB_SEARCH_USES enforced by the cost guard. Does NOT trigger LLM
extraction, skill gap analysis, or any other downstream processing — this
script's only job is to validate the live discovery path exists and is
wired correctly.

If ANTHROPIC_API_KEY is not set, exits cleanly with a clear message (this
is the expected state until a key is added — see README.md "Live API
status").

Usage:
    python scripts/test_live_discovery.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.collection.anthropic_provider import AnthropicWebSearchDiscoveryProvider, LiveAPIKeyMissingError  # noqa: E402
from src.collection.queries import load_first_live_test_queries  # noqa: E402
from src.config.settings import REPO_ROOT, get_settings  # noqa: E402
from src.scoring.relevance import score_discovery_relevance  # noqa: E402
from src.utils.cost_guard import BudgetExceededError, BudgetGuard  # noqa: E402


def main() -> int:
    settings = get_settings()

    if not settings.has_live_api_key:
        print("=" * 72)
        print("LIVE DISCOVERY: SKIPPED")
        print("=" * 72)
        print(
            "ANTHROPIC_API_KEY is not set, so live Anthropic Web Search discovery\n"
            "cannot run. This is expected in offline/portfolio-review mode.\n\n"
            "To run the first live validation once you have a key:\n"
            "  1. Copy .env.example to .env and set ANTHROPIC_API_KEY.\n"
            "  2. Re-run: python scripts/test_live_discovery.py\n\n"
            "This will execute only the first-live-test query set "
            f"({len(load_first_live_test_queries())} queries) with "
            f"MAX_WEB_SEARCH_USES={settings.max_web_search_uses}, respecting "
            f"PROJECT_API_BUDGET_USD={settings.project_api_budget_usd}."
        )
        return 0

    queries = load_first_live_test_queries()
    print(f"Running LIVE discovery for {len(queries)} quer(y/ies): {[q.text for q in queries]}")
    print(f"Budget guard: max_web_search_uses={settings.max_web_search_uses}, budget=${settings.project_api_budget_usd}")

    guard = BudgetGuard(settings, run_id="live_test")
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
        print("This is the first real validation against the Anthropic API — if the")
        print("response shape differs from what src/collection/anthropic_provider.py")
        print("assumes, update parse_web_search_response() and its fixture accordingly.")
        return 1

    print(f"\nWeb searches performed: {result.web_searches_performed}")
    print(f"Jobs discovered: {len(result.jobs)}")

    scored = [(job, score_discovery_relevance(job)) for job in result.jobs]
    scored.sort(key=lambda pair: pair[1].total, reverse=True)
    for job, rel in scored[:10]:
        print(f"  [{rel.total:>5.1f}] {job.title[:60]:<60} {job.source_url}")

    cost = guard.cost_record.total_cost_usd
    print(f"\nEstimated cost this run: ${cost:.4f}" if cost is not None else "\nEstimated cost: unavailable")

    out_dir = REPO_ROOT / "data" / "live_captures"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"live_discovery_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "queries": [q.id for q in queries],
                "jobs": [json.loads(job.model_dump_json()) for job, _ in scored],
                "web_searches_performed": result.web_searches_performed,
                "estimated_cost_usd": cost,
            },
            fh,
            indent=2,
            ensure_ascii=False,
        )
    print(f"\nSaved sanitized capture to: {out_path}")
    print("(data/live_captures/ is gitignored — copy any results you want into")
    print(" data/fixtures/ by hand after reviewing them for sensitive content.)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
