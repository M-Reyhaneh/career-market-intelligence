"""Apply-Now vs Build-First classification.

Explainable, threshold-based — never tells the candidate to delay every
application until every gap is closed.
"""
from __future__ import annotations

from src.config.settings import load_scoring_config
from src.models.enums import ApplyRecommendation
from src.models.recommendation import JobApplyClassification
from src.models.scoring import FitScore


def classify_apply_recommendation(fit: FitScore) -> JobApplyClassification:
    cfg = load_scoring_config()["apply_build_logic"]
    important_gaps = len(fit.missing_required_skills)

    if fit.total >= cfg["apply_now_min_fit"] and important_gaps <= cfg["apply_now_max_important_gaps"]:
        rec = ApplyRecommendation.APPLY_NOW
        rationale = f"Fit {fit.total:.0f} is at/above the apply-now bar with only {important_gaps} important gap(s)."
    elif fit.total >= cfg["apply_build_concurrent_min_fit"]:
        rec = ApplyRecommendation.APPLY_AND_BUILD_CONCURRENTLY
        rationale = (
            f"Fit {fit.total:.0f} is good enough to apply now, but {important_gaps} required-skill gap(s) "
            "would be worth strengthening with a short project in parallel."
        )
    elif fit.total >= cfg["build_quick_proof_min_fit"]:
        rec = ApplyRecommendation.BUILD_QUICK_PROOF_FIRST
        rationale = (
            f"Fit {fit.total:.0f} has a moderate, demonstrable gap ({important_gaps} required skill(s) missing) — "
            "a quick proof-of-skill project before applying would meaningfully improve competitiveness."
        )
    else:
        rec = ApplyRecommendation.LONGER_TERM
        rationale = f"Fit {fit.total:.0f} reflects a substantial gap ({important_gaps} required skill(s) missing) — treat as a longer-term target."

    return JobApplyClassification(
        job_id=fit.job_id,
        recommendation=rec,
        current_fit=fit.total,
        important_missing_skill_count=important_gaps,
        rationale=rationale,
    )
