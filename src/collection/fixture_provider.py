"""Offline discovery provider reading saved fixture data.

This is the default provider (DISCOVERY_MODE=fixture) and what the sample
pipeline, tests, and the Streamlit app run against. Zero network calls,
zero API cost — the recommended workflow is "live search once -> save
result -> develop offline" (see docs/data-sources.md).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.collection.base import DiscoveryProvider, DiscoveryResult, QueryConfig
from src.config.settings import REPO_ROOT
from src.models.enums import ActivityStatus, DiscoveryMethod
from src.models.job import DiscoveredJob

DEFAULT_FIXTURE_PATH = REPO_ROOT / "data" / "fixtures" / "discovery_results.json"


class FixtureDiscoveryProvider(DiscoveryProvider):
    mode = "fixture"

    def __init__(self, fixture_path: Path | None = None):
        self.fixture_path = fixture_path or DEFAULT_FIXTURE_PATH

    def _load_raw(self) -> list[dict]:
        with open(self.fixture_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data["results"]

    def discover(self, queries: list[QueryConfig]) -> DiscoveryResult:
        requested_ids = {q.id: q for q in queries}
        raw = self._load_raw()
        now = datetime.now(timezone.utc)

        jobs: list[DiscoveredJob] = []
        for item in raw:
            query_id = item.get("query_id")
            if query_id not in requested_ids:
                continue
            query = requested_ids[query_id]

            published_at = None
            days_ago = item.get("published_days_ago")
            if days_ago is not None:
                published_at = now - timedelta(days=days_ago)

            jobs.append(
                DiscoveredJob(
                    id=item["id"],
                    source=item["source"],
                    source_job_id=item.get("source_job_id"),
                    source_url=item["source_url"],
                    title=item["title"],
                    company=item.get("company", ""),
                    location=item.get("location", ""),
                    snippet=item.get("snippet", ""),
                    discovery_method=DiscoveryMethod.FIXTURE,
                    discovery_query=query.text,
                    discovered_at=now,
                    first_seen_at=now,
                    last_seen_at=now,
                    published_at=published_at,
                    activity_status=ActivityStatus(item.get("activity_status", "unknown")),
                    search_metadata={"fixture_query_id": query_id},
                )
            )

        queries_executed = [q.id for q in queries]
        return DiscoveryResult(
            jobs=jobs,
            queries_executed=queries_executed,
            web_searches_performed=0,
            usages=[],
            notes="fixture mode: no live web searches performed, cost is $0",
        )
