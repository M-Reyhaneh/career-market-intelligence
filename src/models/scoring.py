from __future__ import annotations

from pydantic import BaseModel, Field

from src.models.enums import FitConfidence


class DiscoveryRelevanceScore(BaseModel):
    """"Is this discovered result relevant enough to investigate further?"

    Deterministic and explainable — always carries its component scores,
    never just a bare total, and is kept fully separate from Job Fit.
    """

    job_id: str
    total: float = Field(ge=0.0, le=100.0)
    title_relevance: float
    family_match: float
    skill_keyword_overlap: float
    domain_relevance: float
    location_relevance: float
    negative_terms_matched: list[str] = Field(default_factory=list)
    matched_family_ids: list[str] = Field(default_factory=list)
    matched_skill_ids: list[str] = Field(default_factory=list)
    explanation: str = ""


class FitComponentScores(BaseModel):
    required_competencies: float
    preferred_competencies: float
    experience_alignment: float
    education_alignment: float
    domain_alignment: float
    location_work_mode: float


class FitScore(BaseModel):
    """Current Job Fit — deterministic, explainable, component-based.

    Only produced when a job's data completeness is sufficient (see
    src/scoring/completeness.py); callers must check `confidence` and
    should not present a job as precisely scored when confidence is low
    and completeness is discovery_only.
    """

    job_id: str
    candidate_id: str
    total: float = Field(ge=0.0, le=100.0)
    components: FitComponentScores
    matched_required_skills: list[str] = Field(default_factory=list)
    matched_preferred_skills: list[str] = Field(default_factory=list)
    missing_required_skills: list[str] = Field(default_factory=list)
    missing_preferred_skills: list[str] = Field(default_factory=list)
    weak_proficiency_skills: list[str] = Field(default_factory=list)
    hard_blockers: list[str] = Field(default_factory=list)
    confidence: FitConfidence
    explanation: str = ""

    @property
    def interpretation(self) -> str:
        if self.total >= 70:
            return "realistic_current_match"
        if self.total >= 50:
            return "possible_with_limited_gap"
        return "significant_gap"
