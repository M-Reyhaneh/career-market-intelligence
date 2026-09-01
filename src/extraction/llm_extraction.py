"""Optional structured LLM extraction — a refinement pass, not a requirement.

STATUS: implemented but NOT YET VALIDATED against a real API response (no
ANTHROPIC_API_KEY has been available during development). The parser
(`parse_llm_extraction_response`) is unit-tested offline against a hand-built
fixture (data/fixtures/llm_extraction_response_sample.json).

Only ever invoked for jobs that already cleared deterministic extraction
with substantial full text — this is a concise, schema-based refinement
("what deterministic parsing plausibly missed"), never a request for long
prose, and every call goes through the shared cost guard.
"""
from __future__ import annotations

import json

from src.config.settings import Settings
from src.models.enums import DataCompleteness, RequirementType
from src.models.job import Job
from src.models.skill import JobSkillRequirement
from src.normalization.skills import get_skill_taxonomy
from src.utils.cost_guard import BudgetGuard

EXTRACTION_SYSTEM_PROMPT = (
    "You extract structured job-requirement data from a job posting. "
    "Return ONLY compact JSON (no prose) with keys: "
    "normalized_title, career_families (list of short strings), seniority, "
    "required_skills (list of short skill names), preferred_skills (list of short skill names), "
    "experience_years (number or null), education_requirement (short string or null), "
    "domain (short string), employment_type (short string), work_mode "
    "(one of onsite/remote/hybrid/unknown), location (short string), "
    "responsibilities_summary (one sentence). "
    "Do not invent a required proficiency level for a skill unless the posting states one."
)


class LLMExtractionUnavailableError(RuntimeError):
    pass


def build_extraction_prompt(job: Job) -> str:
    return f"Job posting text:\n\n{job.full_text}\n\nExtract the structured fields as instructed."


def _map_skill_names(names: list[str]) -> list[str]:
    taxonomy = get_skill_taxonomy()
    resolved: list[str] = []
    for name in names or []:
        skill_id = taxonomy.match_exact(name)
        if skill_id is None:
            found = taxonomy.find_skills_in_text(name)
            skill_id = next(iter(found), None)
        if skill_id and skill_id not in resolved:
            resolved.append(skill_id)
    return resolved


def parse_llm_extraction_response(raw: dict) -> dict:
    """Pure, network-free parser: structured-extraction JSON -> a dict of
    Job-shaped fields (fully unit-testable offline).
    """
    required_ids = _map_skill_names(raw.get("required_skills", []))
    preferred_ids = _map_skill_names(raw.get("preferred_skills", []))

    requirements = [
        JobSkillRequirement(skill_id=sid, requirement_type=RequirementType.REQUIRED, is_hard_requirement=True, confidence=0.85)
        for sid in required_ids
    ] + [
        JobSkillRequirement(skill_id=sid, requirement_type=RequirementType.PREFERRED, is_hard_requirement=False, confidence=0.8)
        for sid in preferred_ids
    ]

    return {
        "normalized_title": raw.get("normalized_title") or "",
        "seniority": raw.get("seniority") or "unspecified",
        "requirements": requirements,
        "experience_requirement_years": raw.get("experience_years"),
        "education_requirement": raw.get("education_requirement") or "",
        "domain": raw.get("domain") or "",
        "employment_type": raw.get("employment_type") or "",
        "work_mode": raw.get("work_mode") or "unknown",
        "responsibilities_summary": raw.get("responsibilities_summary") or "",
    }


class LLMStructuredExtractor:
    def __init__(self, settings: Settings, budget_guard: BudgetGuard):
        if not settings.has_live_api_key:
            raise LLMExtractionUnavailableError(
                "ANTHROPIC_API_KEY is not set. LLM extraction is unavailable in offline mode."
            )
        self.settings = settings
        self.budget_guard = budget_guard

    def _client(self):
        import anthropic

        return anthropic.Anthropic(api_key=self.settings.anthropic_api_key)

    def extract(self, job: Job) -> Job:
        self.budget_guard.check_can_llm_call()
        client = self._client()

        response = client.messages.create(
            model=self.settings.anthropic_model,
            max_tokens=512,
            system=EXTRACTION_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": build_extraction_prompt(job)}],
        )
        text_block = next((b.text for b in response.content if getattr(b, "type", "") == "text"), "{}")
        raw = json.loads(text_block)

        usage = getattr(response, "usage", None)
        self.budget_guard.record_llm_call(
            input_tokens=getattr(usage, "input_tokens", None),
            output_tokens=getattr(usage, "output_tokens", None),
        )

        parsed = parse_llm_extraction_response(raw)
        updated = job.model_copy(update=parsed)
        updated.enrichment_sources = list(set(updated.enrichment_sources + ["llm_extraction"]))
        if len(updated.requirements) >= 6:
            updated.completeness = DataCompleteness.FULL_REQUIREMENTS_AVAILABLE
        return updated
