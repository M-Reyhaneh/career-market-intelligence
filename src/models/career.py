from __future__ import annotations

from pydantic import BaseModel, Field


class CareerFamily(BaseModel):
    id: str
    name: str
    description: str = ""
    title_keywords: list[str] = Field(default_factory=list)
    skill_hints: list[str] = Field(default_factory=list)


class JobCareerFamily(BaseModel):
    """Many-to-many job <-> career family classification."""

    job_id: str
    family_id: str
    is_primary: bool = False
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    classification_method: str = "keyword_heuristic"
