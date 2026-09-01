from __future__ import annotations

from pydantic import BaseModel, Field

from src.models.skill import CandidateSkill, CandidateSkillEvidence


class EducationRecord(BaseModel):
    degree: str
    field: str
    institution: str = ""
    level: str = ""  # bsc / msc / phd_in_progress / etc, free text for display


class CandidateProfile(BaseModel):
    id: str = "primary_candidate"
    name: str = "Candidate"
    education: list[EducationRecord] = Field(default_factory=list)
    skills: list[CandidateSkill] = Field(default_factory=list)
    evidence: list[CandidateSkillEvidence] = Field(default_factory=list)
    target_locations: list[str] = Field(default_factory=lambda: ["Iran", "Remote"])
    open_to_work_modes: list[str] = Field(default_factory=lambda: ["remote", "hybrid", "onsite"])
    years_professional_experience: float = 0.0
    # Free-text problem-domain affinities (e.g. "bioinformatics", "healthcare",
    # "research") used only for FitScore.components.domain_alignment — kept
    # separate from skill matching so domain fit and skill fit never double-count.
    domain_strengths: list[str] = Field(default_factory=list)
    notes: str = ""

    def skill_ids(self) -> set[str]:
        return {s.skill_id for s in self.skills}

    def proficiency_for(self, skill_id: str):
        for s in self.skills:
            if s.skill_id == skill_id:
                return s.proficiency
        return None

    def evidence_for(self, skill_id: str) -> list[CandidateSkillEvidence]:
        return [e for e in self.evidence if e.skill_id == skill_id]
