from __future__ import annotations

from pydantic import BaseModel, Field

from src.models.enums import ApplyRecommendation, ProjectEffort


class ProjectRecommendation(BaseModel):
    """A Portfolio Gap Solver output: a reusable project idea targeting a
    recurring bundle of missing market-demanded skills, not a one-off
    per-job suggestion.
    """

    id: str
    title: str
    rationale: str
    skills_demonstrated: list[str] = Field(default_factory=list)
    effort: ProjectEffort
    estimated_hours_range: str = ""
    target_career_family_ids: list[str] = Field(default_factory=list)
    relevant_job_count: int = 0
    expected_skill_unlock_effect: str = ""
    suggested_deliverables: list[str] = Field(default_factory=list)
    recommended_github_artifacts: list[str] = Field(default_factory=list)


class JobApplyClassification(BaseModel):
    job_id: str
    recommendation: ApplyRecommendation
    current_fit: float
    important_missing_skill_count: int
    rationale: str = ""
