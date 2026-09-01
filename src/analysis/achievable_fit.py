"""Near-Term Achievable Fit — how competitive could the candidate become
within roughly 1-3 months of focused preparation?

Explicitly NOT a precise prediction: an explainable estimate built by
simulating the candidate closing their *learnable* skill gaps (via the same
deterministic fit model used for Current Fit / Skill Unlock) while treating
multi-year experience requirements and senior/lead/principal seniority
bars as blockers a short project sprint cannot remove.
"""
from __future__ import annotations

from src.config.settings import load_scoring_config
from src.models.analysis import NearTermAchievableFit
from src.models.candidate import CandidateProfile
from src.models.enums import FitConfidence, Proficiency
from src.models.job import Job
from src.models.skill import CandidateSkill
from src.normalization.text import normalize_text
from src.scoring.fit import compute_job_fit

_ASSUMPTIONS = [
    "Assumes roughly 10-20 focused hours/week of study and building over the horizon.",
    "Assumes a missing skill can be credibly demonstrated via a portfolio project rather than requiring prior professional/production use.",
    "Does not assume multi-year professional-experience requirements or senior/lead-level scope can be closed in this horizon.",
]


def _simulate_closing_gaps(candidate: CandidateProfile, skill_ids: list[str], target: Proficiency) -> CandidateProfile:
    updated = candidate.model_copy(deep=True)
    existing = {s.skill_id for s in updated.skills}
    updated.skills = [s for s in updated.skills if s.skill_id not in skill_ids]
    for skill_id in skill_ids:
        updated.skills.append(CandidateSkill(skill_id=skill_id, proficiency=target, notes="simulated (Near-Term Achievable Fit)"))
    return updated


def compute_near_term_fit(job: Job, candidate: CandidateProfile) -> NearTermAchievableFit | None:
    current = compute_job_fit(job, candidate)
    if current is None:
        return None

    cfg = load_scoring_config()["achievable_fit"]
    target_proficiency = Proficiency.WORKING

    unrealistic_blockers: list[str] = []

    seniority_norm = normalize_text(job.seniority)
    if any(normalize_text(k) in seniority_norm for k in cfg["seniority_blockers"]):
        unrealistic_blockers.append(f"Role seniority ('{job.seniority}') implies scope beyond a 1-3 month preparation horizon.")

    years_required = job.experience_requirement_years
    if years_required is not None and years_required >= cfg["unrealistic_experience_years_threshold"]:
        unrealistic_blockers.append(
            f"Requires {years_required:.0f}+ years of professional experience, which cannot be closed via short-term preparation."
        )

    learnable_skill_ids = list(dict.fromkeys(current.missing_required_skills + current.missing_preferred_skills))
    simulated_candidate = _simulate_closing_gaps(candidate, learnable_skill_ids, target_proficiency)
    simulated = compute_job_fit(job, simulated_candidate)
    simulated_high = simulated.total if simulated else current.total

    max_gain = cfg["max_gain_per_learnable_skill"] * max(1, len(learnable_skill_ids))
    achievable_fit_high = min(simulated_high, current.total + max_gain)

    if unrealistic_blockers:
        # A blocker outside the skill model caps how far preparation alone
        # can move the needle, regardless of how many skills close.
        achievable_fit_high = min(achievable_fit_high, current.total + 15.0)

    achievable_fit_high = round(min(100.0, max(current.total, achievable_fit_high)), 1)
    achievable_fit_low = round(current.total + 0.35 * (achievable_fit_high - current.total), 1)

    penalty = min(cfg["max_confidence_penalty"], cfg["confidence_penalty_per_missing_required"] * len(current.missing_required_skills))
    if penalty >= 24:
        penalty_confidence = FitConfidence.LOW
    elif penalty >= 12:
        penalty_confidence = FitConfidence.MEDIUM
    else:
        penalty_confidence = FitConfidence.HIGH
    confidence_rank = {FitConfidence.LOW: 0, FitConfidence.MEDIUM: 1, FitConfidence.HIGH: 2}
    confidence = min([current.confidence, penalty_confidence], key=lambda c: confidence_rank[c])

    explanation = (
        f"current={current.total:.0f} -> achievable {achievable_fit_low:.0f}-{achievable_fit_high:.0f} "
        f"by closing {len(learnable_skill_ids)} learnable skill gap(s)"
        + (f"; capped by blocker(s): {'; '.join(unrealistic_blockers)}" if unrealistic_blockers else "")
    )

    return NearTermAchievableFit(
        job_id=job.id,
        candidate_id=candidate.id,
        current_fit=current.total,
        achievable_fit_low=achievable_fit_low,
        achievable_fit_high=achievable_fit_high,
        confidence=confidence,
        skills_to_improve=learnable_skill_ids,
        unrealistic_blockers=unrealistic_blockers,
        key_assumptions=list(_ASSUMPTIONS),
        explanation=explanation,
    )
