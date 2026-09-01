from __future__ import annotations

from src.models.enums import DataCompleteness, FitConfidence
from src.scoring.completeness import can_compute_fit, confidence_for, infer_completeness


def test_discovery_only_cannot_compute_fit():
    assert can_compute_fit(DataCompleteness.DISCOVERY_ONLY) is False


def test_substantially_enriched_can_compute_fit():
    assert can_compute_fit(DataCompleteness.SUBSTANTIALLY_ENRICHED) is True


def test_full_requirements_available_can_compute_fit():
    assert can_compute_fit(DataCompleteness.FULL_REQUIREMENTS_AVAILABLE) is True


def test_confidence_downgraded_for_sparse_requirements():
    # substantially_enriched normally maps to medium, but with almost no
    # requirement rows it should be downgraded to low.
    conf = confidence_for(DataCompleteness.SUBSTANTIALLY_ENRICHED, requirement_count=1)
    assert conf == FitConfidence.LOW


def test_confidence_high_requires_enough_requirement_rows():
    conf_sparse = confidence_for(DataCompleteness.FULL_REQUIREMENTS_AVAILABLE, requirement_count=2)
    conf_rich = confidence_for(DataCompleteness.FULL_REQUIREMENTS_AVAILABLE, requirement_count=8)
    assert conf_sparse != FitConfidence.HIGH
    assert conf_rich == FitConfidence.HIGH


def test_infer_completeness_no_snippet_no_text_is_discovery_only():
    result = infer_completeness(has_snippet=False, has_full_text=False, requirement_count=0, is_llm_extracted=False)
    assert result == DataCompleteness.DISCOVERY_ONLY


def test_infer_completeness_snippet_alone_never_reaches_full():
    # A rich-looking snippet alone (no structured requirements) should cap
    # at partially_enriched — snippets are never treated as full requirements.
    result = infer_completeness(has_snippet=True, has_full_text=False, requirement_count=0, is_llm_extracted=False)
    assert result == DataCompleteness.PARTIALLY_ENRICHED


def test_infer_completeness_full_text_with_llm_and_many_requirements_is_full():
    result = infer_completeness(has_snippet=True, has_full_text=True, requirement_count=7, is_llm_extracted=True)
    assert result == DataCompleteness.FULL_REQUIREMENTS_AVAILABLE


def test_infer_completeness_full_text_without_llm_caps_below_full():
    result = infer_completeness(has_snippet=True, has_full_text=True, requirement_count=8, is_llm_extracted=False)
    assert result == DataCompleteness.SUBSTANTIALLY_ENRICHED
