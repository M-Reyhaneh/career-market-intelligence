from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field

from src.models.enums import ActivityStatus, DataCompleteness, DiscoveryMethod, WorkMode
from src.models.skill import JobSkillRequirement


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class JobSource(BaseModel):
    id: str
    name: str
    domain: str
    country: str = "Iran"


class DiscoveredJob(BaseModel):
    """Raw output of a discovery pass — provenance-first, minimal inference.

    This is what a discovery provider (fixture/mock/live web-search) hands
    back. Nothing here is a claim about job *requirements* — that only
    happens after extraction (see src/extraction) and is represented on
    the richer `Job` model below.
    """

    id: str
    source: str  # JobSource.id
    source_job_id: str | None = None
    source_url: str
    title: str
    company: str = ""
    location: str = ""
    snippet: str = ""

    discovery_method: DiscoveryMethod = DiscoveryMethod.FIXTURE
    discovery_query: str = ""  # first/primary query text that found this job
    # Every distinct query text that discovered this same URL (see
    # src/collection/tavily_provider.py's cross-query dedup). A job found
    # by 3 queries is one DiscoveredJob with 3 entries here, never 3
    # separate jobs — see docs/data-sources.md "Deduplication across
    # search queries".
    discovered_by_queries: list[str] = Field(default_factory=list)
    discovered_at: datetime = Field(default_factory=_utcnow)
    first_seen_at: datetime = Field(default_factory=_utcnow)
    last_seen_at: datetime = Field(default_factory=_utcnow)
    published_at: datetime | None = None

    activity_status: ActivityStatus = ActivityStatus.UNKNOWN
    search_metadata: dict = Field(default_factory=dict)


class Job(DiscoveredJob):
    """A discovered job, optionally enriched with structured requirements.

    Career-family membership is many-to-many and lives on `JobCareerFamily`
    records (see src/models/career.py), not as a single field here.
    """

    normalized_title: str = ""
    seniority: str = ""  # junior / mid / senior / unknown, free text
    employment_type: str = ""
    work_mode: WorkMode = WorkMode.UNKNOWN
    domain: str = ""
    experience_requirement_years: float | None = None
    education_requirement: str = ""
    responsibilities_summary: str = ""

    requirements: list[JobSkillRequirement] = Field(default_factory=list)

    completeness: DataCompleteness = DataCompleteness.DISCOVERY_ONLY
    enrichment_sources: list[str] = Field(default_factory=list)
    full_text: str = ""  # populated only when substantially/fully enriched

    vacancy_group_id: str | None = None

    @property
    def is_llm_extracted(self) -> bool:
        return "llm_extraction" in self.enrichment_sources


class VacancyMembership(BaseModel):
    job_id: str
    vacancy_group_id: str
    match_method: str  # exact_source_id / cross_source_heuristic / manual
    match_confidence: float = Field(ge=0.0, le=1.0, default=1.0)


class VacancyGroup(BaseModel):
    """Groups multiple source listings believed to be the same underlying role.

    Uncertain cross-source matches stay reviewable via VacancyMembership's
    match_confidence rather than being silently merged or deleted.
    """

    id: str
    canonical_title: str
    canonical_company: str = ""
    member_job_ids: list[str] = Field(default_factory=list)
