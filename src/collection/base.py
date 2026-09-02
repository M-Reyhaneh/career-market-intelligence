"""Discovery provider interface.

Every provider (fixture / mock / live Anthropic Web Search) implements the
same `DiscoveryProvider.discover()` contract so the rest of the pipeline
never needs to know which one produced a batch of `DiscoveredJob`s. This is
what makes "switch fixture -> live with one config flag" possible (see
DISCOVERY_MODE in .env.example and src/collection/factory.py).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from src.models.job import DiscoveredJob
from src.models.run import APIUsage


@dataclass
class QueryConfig:
    id: str
    # Loose intent tag for grouping/documentation only — NEVER used to
    # classify a discovered job (see data/config/queries.yaml and
    # src/scoring/families.py). A job found via a "Python Developer" query
    # can still be classified as ai_automation; classification only looks
    # at the job's own title/snippet/skills.
    career_family: str
    language: str
    text: str
    target_sources: list[str] = field(default_factory=list)
    # "core" (compact, default for any live run) or "expanded" (full
    # taxonomy, never runs automatically — see docs/data-sources.md).
    tier: str = "core"


@dataclass
class DiscoveryResult:
    """What a provider hands back for one discovery pass."""

    jobs: list[DiscoveredJob]
    queries_executed: list[str]
    web_searches_performed: int
    usages: list[APIUsage]
    notes: str = ""


class DiscoveryProvider(ABC):
    mode: str

    @abstractmethod
    def discover(self, queries: list[QueryConfig]) -> DiscoveryResult:
        """Run discovery for the given queries and return raw DiscoveredJobs.

        Implementations must NOT perform unbounded work: live providers in
        particular must respect MAX_WEB_SEARCH_USES (see src/utils/cost_guard.py).
        """
        raise NotImplementedError
