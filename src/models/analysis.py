from __future__ import annotations

from pydantic import BaseModel, Field

from src.models.enums import FitConfidence


class SkillGapEntry(BaseModel):
    """One recurring missing/weak skill, aggregated across a set of jobs."""

    skill_id: str
    required_count: int = 0
    preferred_count: int = 0
    total_jobs_considered: int = 0
    career_family_ids: list[str] = Field(default_factory=list)
    example_job_ids: list[str] = Field(default_factory=list)

    @property
    def frequency(self) -> float:
        if self.total_jobs_considered == 0:
            return 0.0
        return (self.required_count + self.preferred_count) / self.total_jobs_considered


class SkillUnlockResult(BaseModel):
    """Simulated impact of the candidate acquiring one missing skill.

    This is a SIMULATION, not a causal guarantee — see docs/scoring.md.
    """

    skill_id: str
    jobs_requiring_skill: int
    solo_unlock_count: int  # jobs that cross the fit threshold from this skill alone
    partial_help_count: int  # jobs whose fit improves but stay below threshold
    average_fit_improvement: float
    jobs_crossing_target_threshold: list[str] = Field(default_factory=list)


class NearTermAchievableFit(BaseModel):
    """Estimate of how competitive the candidate could become within
    approximately 1-3 months of focused preparation. Not a precise
    prediction — an explainable, assumption-transparent estimate.
    """

    job_id: str
    candidate_id: str
    current_fit: float
    achievable_fit_low: float
    achievable_fit_high: float
    confidence: FitConfidence
    skills_to_improve: list[str] = Field(default_factory=list)
    unrealistic_blockers: list[str] = Field(default_factory=list)
    key_assumptions: list[str] = Field(default_factory=list)
    explanation: str = ""


class CareerPathSnapshot(BaseModel):
    """Current-market comparison across one career family.

    Deliberately named "snapshot" (not "market opportunity score") because
    discovery is a sample, not a census — see docs/data-quality.md.
    """

    family_id: str
    discovered_job_count: int
    sufficiently_enriched_count: int
    median_current_fit: float | None
    average_current_fit: float | None
    pct_high_fit_jobs: float | None
    median_gap_size: float | None
    top_missing_skills: list[str] = Field(default_factory=list)
    median_achievable_fit: float | None
    sample_confidence: FitConfidence
    notes: str = ""
