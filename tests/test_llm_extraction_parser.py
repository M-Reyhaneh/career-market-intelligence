from __future__ import annotations

import json

from src.config.settings import REPO_ROOT
from src.extraction.llm_extraction import parse_llm_extraction_response
from src.models.enums import RequirementType


def _load_fixture() -> dict:
    path = REPO_ROOT / "data" / "fixtures" / "llm_extraction_response_sample.json"
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def test_parses_required_and_preferred_skills():
    raw = _load_fixture()
    parsed = parse_llm_extraction_response(raw)
    required_ids = {r.skill_id for r in parsed["requirements"] if r.requirement_type == RequirementType.REQUIRED}
    preferred_ids = {r.skill_id for r in parsed["requirements"] if r.requirement_type == RequirementType.PREFERRED}
    assert "python" in required_ids
    assert "fastapi" in required_ids
    assert "git" in preferred_ids


def test_maps_free_text_skill_names_to_taxonomy_ids():
    raw = _load_fixture()
    parsed = parse_llm_extraction_response(raw)
    skill_ids = {r.skill_id for r in parsed["requirements"]}
    assert "rag" in skill_ids  # from "Retrieval-Augmented Generation (RAG)"


def test_unknown_skill_names_are_dropped_not_invented():
    raw = {"required_skills": ["Underwater Basket Weaving"], "preferred_skills": []}
    parsed = parse_llm_extraction_response(raw)
    assert parsed["requirements"] == []


def test_experience_and_education_passthrough():
    raw = _load_fixture()
    parsed = parse_llm_extraction_response(raw)
    assert parsed["experience_requirement_years"] == 1
    assert "bachelor" in parsed["education_requirement"].lower()
