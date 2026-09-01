"""In-memory synthetic discovery provider.

Useful for unit/pipeline tests that want deterministic, dependency-free
discovery output without touching the (larger, curated) fixture file on
disk. Not used by the default sample pipeline — that uses
FixtureDiscoveryProvider so the shipped fixtures stay the single source of
"realistic sample data" (see docs/data-quality.md).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from src.collection.base import DiscoveryProvider, DiscoveryResult, QueryConfig
from src.models.enums import ActivityStatus, DiscoveryMethod
from src.models.job import DiscoveredJob

_TITLE_TEMPLATES = {
    "data_science": "Data Scientist ({lang})",
    "ai_engineering": "AI Engineer ({lang})",
    "data_analytics": "Data Analyst ({lang})",
    "machine_learning_eng": "Machine Learning Engineer ({lang})",
    "generative_ai": "Generative AI / LLM Engineer ({lang})",
    "bioinformatics": "Bioinformatics Scientist ({lang})",
    "marketing_commercial_analytics": "Marketing Analyst ({lang})",
}


class MockDiscoveryProvider(DiscoveryProvider):
    mode = "mock"

    def __init__(self, jobs_per_query: int = 2, mock_source: str = "jobinja"):
        self.jobs_per_query = jobs_per_query
        self.mock_source = mock_source

    def discover(self, queries: list[QueryConfig]) -> DiscoveryResult:
        now = datetime.now(timezone.utc)
        jobs: list[DiscoveredJob] = []
        for q in queries:
            title_template = _TITLE_TEMPLATES.get(q.career_family, "{lang} Role")
            for i in range(self.jobs_per_query):
                job_id = f"mock_{q.id}_{i}"
                jobs.append(
                    DiscoveredJob(
                        id=job_id,
                        source=self.mock_source,
                        source_job_id=job_id,
                        source_url=f"https://{self.mock_source}.ir/mock/{job_id}",
                        title=title_template.format(lang=q.language.upper()),
                        company=f"Mock Company {i+1}",
                        location="Tehran, Iran",
                        snippet=f"Mock discovery snippet for query '{q.text}' mentioning python, sql, machine learning.",
                        discovery_method=DiscoveryMethod.MOCK,
                        discovery_query=q.text,
                        discovered_at=now,
                        first_seen_at=now,
                        last_seen_at=now,
                        published_at=now - timedelta(days=i),
                        activity_status=ActivityStatus.PROBABLY_ACTIVE,
                        search_metadata={"mock": True, "query_id": q.id},
                    )
                )

        return DiscoveryResult(
            jobs=jobs,
            queries_executed=[q.id for q in queries],
            web_searches_performed=0,
            usages=[],
            notes="mock mode: synthetic in-memory results, no cost",
        )
