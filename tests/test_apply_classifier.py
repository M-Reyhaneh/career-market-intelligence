from __future__ import annotations

from src.models.enums import ApplyRecommendation, FitConfidence
from src.models.scoring import FitComponentScores, FitScore
from src.recommendations.apply_classifier import classify_apply_recommendation


def _fit(total: float, missing_required: list[str] | None = None) -> FitScore:
    return FitScore(
        job_id="j1",
        candidate_id="c1",
        total=total,
        components=FitComponentScores(
            required_competencies=total, preferred_competencies=total, experience_alignment=total,
            education_alignment=total, domain_alignment=total, location_work_mode=total,
        ),
        missing_required_skills=missing_required or [],
        confidence=FitConfidence.MEDIUM,
    )


def test_high_fit_no_gaps_is_apply_now():
    result = classify_apply_recommendation(_fit(85, missing_required=[]))
    assert result.recommendation == ApplyRecommendation.APPLY_NOW


def test_high_fit_with_gap_is_apply_and_build():
    result = classify_apply_recommendation(_fit(75, missing_required=["docker", "kubernetes"]))
    assert result.recommendation == ApplyRecommendation.APPLY_AND_BUILD_CONCURRENTLY


def test_moderate_fit_is_build_quick_proof_first():
    result = classify_apply_recommendation(_fit(45, missing_required=["sql"]))
    assert result.recommendation == ApplyRecommendation.BUILD_QUICK_PROOF_FIRST


def test_low_fit_is_longer_term():
    result = classify_apply_recommendation(_fit(20, missing_required=["sql", "docker", "kubernetes"]))
    assert result.recommendation == ApplyRecommendation.LONGER_TERM


def test_does_not_delay_every_application():
    # Sanity: not every job should default to "longer term" — a reasonably
    # good fit is actionable immediately.
    result = classify_apply_recommendation(_fit(72, missing_required=[]))
    assert result.recommendation != ApplyRecommendation.LONGER_TERM
