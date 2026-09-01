"""Data-completeness gating.

Central place that answers: "do we know enough about this job to compute a
trustworthy Current Job Fit score, and if so, how confident should we be?"
Search snippets are never treated as full requirements here.
"""
from __future__ import annotations

from src.config.settings import load_scoring_config
from src.models.enums import DataCompleteness, FitConfidence, completeness_at_least


def can_compute_fit(completeness: DataCompleteness) -> bool:
    cfg = load_scoring_config()["completeness_confidence"]
    minimum = DataCompleteness(cfg["min_completeness_for_fit"])
    return completeness_at_least(completeness, minimum)


def confidence_for(completeness: DataCompleteness, requirement_count: int) -> FitConfidence:
    """Confidence starts from the completeness label, then can be
    downgraded if the extraction actually produced very few structured
    requirement rows (a job marked "substantially_enriched" with only one
    parsed requirement isn't really medium confidence).
    """
    cfg = load_scoring_config()["completeness_confidence"]
    base = FitConfidence(cfg["confidence_by_completeness"][completeness.value])

    min_medium = cfg["min_requirements_for_medium_confidence"]
    min_high = cfg["min_requirements_for_high_confidence"]

    if base == FitConfidence.HIGH and requirement_count < min_high:
        base = FitConfidence.MEDIUM
    if base == FitConfidence.MEDIUM and requirement_count < min_medium:
        base = FitConfidence.LOW

    return base


def infer_completeness(*, has_snippet: bool, has_full_text: bool, requirement_count: int, is_llm_extracted: bool) -> DataCompleteness:
    """Deterministic default for pipelines that haven't explicitly set
    completeness on a Job — enrichment steps are still free to set it
    directly when they have more specific knowledge.

    `has_snippet` here means "a snippet substantial enough to signal real
    content" (callers decide that threshold) — it is NOT treated as
    evidence of structured requirements; only `requirement_count` and
    `has_full_text` can push a job above PARTIALLY_ENRICHED.
    """
    if has_full_text and requirement_count >= 6 and is_llm_extracted:
        return DataCompleteness.FULL_REQUIREMENTS_AVAILABLE
    if has_full_text or requirement_count >= 3:
        return DataCompleteness.SUBSTANTIALLY_ENRICHED
    if requirement_count >= 1 or has_snippet:
        return DataCompleteness.PARTIALLY_ENRICHED
    return DataCompleteness.DISCOVERY_ONLY
