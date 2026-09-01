"""Deterministic structured-requirement extraction.

Parses enriched job description text (see data/fixtures/enriched_descriptions.json
for the expected Required/Preferred/Experience/Education section pattern)
into structured `JobSkillRequirement` rows without calling an LLM. This is
the "do deterministic processing before LLM processing" step from the spec
— LLM extraction (src/extraction/llm_extraction.py) is only ever a
second-pass refinement, never a replacement for this.

Never invents a `required_level` the text doesn't state.
"""
from __future__ import annotations

import re

from src.models.enums import RequirementType, WorkMode
from src.models.skill import JobSkillRequirement
from src.normalization.skills import get_skill_taxonomy
from src.normalization.text import normalize_text

_SECTION_MARKERS: list[tuple[str, str]] = [
    (r"required\s*:", "required"),
    (r"نیازمندی[‌ ]*های الزامی\s*:", "required"),
    (r"preferred\s*:", "preferred"),
    (r"مزیت محسوب می[‌ ]*شود\s*:", "preferred"),
    (r"ترجیحاً?\s*:", "preferred"),
    (r"experience\s*:", "experience"),
    (r"سابقه کار\s*:", "experience"),
    (r"education\s*:", "education"),
    (r"تحصیلات\s*:", "education"),
    (r"responsibilities\s*:", "responsibilities"),
    (r"وظایف\s*:", "responsibilities"),
]

_EXPERIENCE_NUMBER_RE = re.compile(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years|سال)", re.IGNORECASE)

_SENIORITY_KEYWORDS = {
    "senior": "senior",
    "lead": "lead",
    "principal": "principal",
    "ارشد": "senior",
    "junior": "junior",
    "entry": "junior",
    "کارآموز": "intern",
    "intern": "intern",
}

_REMOTE_KEYWORDS = ["remote", "دورکاری", "دور کاری"]
_HYBRID_KEYWORDS = ["hybrid", "ترکیبی", "هیبرید"]


def _find_marker_spans(text: str) -> list[tuple[int, int, str]]:
    spans = []
    for pattern, category in _SECTION_MARKERS:
        for m in re.finditer(pattern, text, flags=re.IGNORECASE):
            spans.append((m.start(), m.end(), category))
    spans.sort(key=lambda s: s[0])
    return spans


def _segments_by_category(text: str) -> dict[str, list[str]]:
    spans = _find_marker_spans(text)
    segments: dict[str, list[str]] = {}
    for i, (_, end, category) in enumerate(spans):
        next_start = spans[i + 1][0] if i + 1 < len(spans) else len(text)
        segment = text[end:next_start].strip(" \n\t.،,")
        segments.setdefault(category, []).append(segment)
    return segments


def extract_requirements_from_text(text: str) -> list[JobSkillRequirement]:
    """Extract structured requirement rows from Required/Preferred sections."""
    if not text:
        return []
    segments = _segments_by_category(text)
    taxonomy = get_skill_taxonomy()
    requirements: list[JobSkillRequirement] = []
    seen: set[tuple[str, str]] = set()

    for category, req_type, is_hard in (
        ("required", RequirementType.REQUIRED, True),
        ("preferred", RequirementType.PREFERRED, False),
    ):
        for segment in segments.get(category, []):
            skill_ids = taxonomy.find_skills_in_text(segment)
            for skill_id in skill_ids:
                key = (skill_id, req_type.value)
                if key in seen:
                    continue
                seen.add(key)
                requirements.append(
                    JobSkillRequirement(
                        skill_id=skill_id,
                        requirement_type=req_type,
                        required_level=None,
                        is_hard_requirement=is_hard,
                        evidence_text=segment[:220],
                        confidence=0.8,
                    )
                )
    return requirements


def extract_experience_years(text: str) -> float | None:
    if not text:
        return None
    segments = _segments_by_category(text).get("experience", [])
    search_space = " ".join(segments) if segments else text
    match = _EXPERIENCE_NUMBER_RE.search(search_space)
    if not match:
        return None
    return float(match.group(1))


def extract_education_requirement(text: str) -> str:
    segments = _segments_by_category(text).get("education", [])
    return segments[0] if segments else ""


def extract_responsibilities_summary(text: str) -> str:
    segments = _segments_by_category(text).get("responsibilities", [])
    return segments[0] if segments else ""


def infer_seniority(title: str, text: str = "") -> str:
    combined_norm = normalize_text(f"{title} {text}")
    for keyword, label in _SENIORITY_KEYWORDS.items():
        if normalize_text(keyword) in combined_norm:
            return label
    return "unspecified"


def infer_work_mode(location: str, text: str = "") -> WorkMode:
    combined_norm = normalize_text(f"{location} {text}")
    if any(normalize_text(k) in combined_norm for k in _REMOTE_KEYWORDS):
        return WorkMode.REMOTE
    if any(normalize_text(k) in combined_norm for k in _HYBRID_KEYWORDS):
        return WorkMode.HYBRID
    if location.strip():
        return WorkMode.ONSITE
    return WorkMode.UNKNOWN
