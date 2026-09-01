from __future__ import annotations

from pydantic import BaseModel, Field

from src.models.enums import (
    EvidenceSource,
    EvidenceStrength,
    Proficiency,
    RequirementType,
    SkillCategory,
)


class Skill(BaseModel):
    id: str
    name: str
    category: SkillCategory
    aliases: list[str] = Field(default_factory=list)


class CandidateSkill(BaseModel):
    """Proficiency is kept separate from evidence (see CandidateSkillEvidence).

    Strong evidence does NOT automatically imply advanced proficiency.
    """

    skill_id: str
    proficiency: Proficiency
    notes: str = ""


class CandidateSkillEvidence(BaseModel):
    skill_id: str
    evidence_source: EvidenceSource
    evidence_strength: EvidenceStrength
    description: str = ""


class JobSkillRequirement(BaseModel):
    """A single structured requirement extracted from a job's text.

    `required_level` is left as None when the ad does not state one —
    never invent a proficiency bar the posting doesn't mention.
    """

    skill_id: str
    requirement_type: RequirementType
    required_level: Proficiency | None = None
    is_hard_requirement: bool = False
    evidence_text: str = ""
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
