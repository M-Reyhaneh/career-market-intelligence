"""Current Job Fit — deterministic, explainable, component-based scoring.

Never asks an LLM for a bare 0-100 number. Every component is computed
from structured signals (candidate skills/proficiency/evidence vs. a job's
structured requirements) with weights loaded from data/config/scoring.yaml.
"""
from __future__ import annotations

from src.config.settings import load_scoring_config
from src.models.candidate import CandidateProfile
from src.models.enums import FitConfidence, Proficiency, RequirementType
from src.models.job import Job
from src.models.scoring import FitComponentScores, FitScore
from src.normalization.text import normalize_text
from src.scoring.completeness import can_compute_fit, confidence_for

_DEGREE_RANK = {"bsc": 1, "bachelor": 1, "کارشناسی": 1, "msc": 2, "master": 2, "کارشناسی ارشد": 2, "phd": 3, "دکتری": 3}


def _proficiency_strength(prof: Proficiency | None, scale: dict) -> float:
    if prof is None:
        return scale[Proficiency.NONE.value]
    return scale[prof.value]


def _competency_component(job: Job, candidate: CandidateProfile, req_type: RequirementType, scale: dict) -> tuple[float, list[str], list[str], list[str], list[str]]:
    """Returns (score_0_100, matched, missing, weak_proficiency, hard_blockers)."""
    reqs = [r for r in job.requirements if r.requirement_type == req_type]
    if not reqs:
        return 100.0, [], [], [], []

    matched, missing, weak, blockers = [], [], [], []
    total_credit = 0.0
    for req in reqs:
        candidate_prof = candidate.proficiency_for(req.skill_id)
        candidate_strength = _proficiency_strength(candidate_prof, scale)

        if candidate_prof is None or candidate_prof == Proficiency.NONE:
            missing.append(req.skill_id)
            if req.is_hard_requirement and req_type == RequirementType.REQUIRED:
                blockers.append(req.skill_id)
            continue

        if req.required_level is not None:
            required_strength = scale[req.required_level.value]
            credit = min(1.0, candidate_strength / required_strength) if required_strength > 0 else 1.0
            if credit < 1.0:
                weak.append(req.skill_id)
        else:
            credit = 1.0  # ad doesn't state a bar; any real proficiency counts fully

        matched.append(req.skill_id)
        total_credit += credit

    score = 100.0 * total_credit / len(reqs)
    return score, matched, missing, weak, blockers


def _experience_alignment(job: Job, candidate: CandidateProfile) -> float:
    if job.experience_requirement_years is None:
        return 75.0  # unstated requirement: neutral, not penalized
    if job.experience_requirement_years <= 0:
        return 100.0
    ratio = candidate.years_professional_experience / job.experience_requirement_years
    return round(min(1.0, ratio) * 100, 2)


def _education_alignment(job: Job, candidate: CandidateProfile) -> float:
    req_norm = normalize_text(job.education_requirement)
    if not req_norm:
        return 80.0  # no stated requirement: neutral-positive default

    required_rank = 0
    for key, rank in _DEGREE_RANK.items():
        if normalize_text(key) in req_norm:
            required_rank = max(required_rank, rank)
    if required_rank == 0:
        return 80.0

    candidate_rank = 0
    for edu in candidate.education:
        level_norm = normalize_text(edu.level or edu.degree)
        for key, rank in _DEGREE_RANK.items():
            if normalize_text(key) in level_norm:
                candidate_rank = max(candidate_rank, rank)

    if candidate_rank >= required_rank:
        return 100.0
    if candidate_rank == 0:
        return 40.0
    return round(100.0 * candidate_rank / required_rank, 2)


def _domain_alignment(job: Job, candidate: CandidateProfile) -> float:
    domain_norm = normalize_text(job.domain)
    if not domain_norm:
        return 60.0  # unknown domain: mild neutral default
    for strength in candidate.domain_strengths:
        if normalize_text(strength) in domain_norm or domain_norm in normalize_text(strength):
            return 100.0
    return 45.0


def _location_work_mode(job: Job, candidate: CandidateProfile) -> float:
    score = 0.0
    loc_norm = normalize_text(job.location)
    if not loc_norm:
        score += 20.0  # unknown location: partial credit, not a penalty
    else:
        targets = {normalize_text(t) for t in candidate.target_locations}
        if any(t in loc_norm for t in targets if t) or "remote" in loc_norm:
            score += 40.0
        else:
            score += 10.0

    mode = job.work_mode.value
    if mode == "unknown":
        score += 30.0
    elif mode in {m.lower() for m in candidate.open_to_work_modes}:
        score += 60.0
    else:
        score += 15.0

    return round(min(100.0, score), 2)


def compute_job_fit(job: Job, candidate: CandidateProfile) -> FitScore | None:
    """Returns None when data completeness is insufficient — callers must
    not present a precise fit score for discovery-only jobs.
    """
    if not can_compute_fit(job.completeness):
        return None
    if not job.requirements:
        # No structured requirements extracted yet (e.g. a rich-looking
        # snippet with no formal Required/Preferred section): computing a
        # component score against an empty requirement list would trivially
        # read as a perfect match, which is exactly the "snippet != full
        # requirements" trap this product is designed to avoid.
        return None

    cfg = load_scoring_config()["job_fit"]
    weights = cfg["weights"]
    scale = cfg["proficiency_scale"]

    req_score, req_matched, req_missing, req_weak, req_blockers = _competency_component(
        job, candidate, RequirementType.REQUIRED, scale
    )
    pref_score, pref_matched, pref_missing, pref_weak, _ = _competency_component(
        job, candidate, RequirementType.PREFERRED, scale
    )
    exp_score = _experience_alignment(job, candidate)
    edu_score = _education_alignment(job, candidate)
    domain_score = _domain_alignment(job, candidate)
    location_score = _location_work_mode(job, candidate)

    total = (
        weights["required_competencies"] * req_score
        + weights["preferred_competencies"] * pref_score
        + weights["experience_alignment"] * exp_score
        + weights["education_alignment"] * edu_score
        + weights["domain_alignment"] * domain_score
        + weights["location_work_mode"] * location_score
    )
    total = round(max(0.0, min(100.0, total)), 2)

    requirement_count = len(job.requirements)
    confidence = confidence_for(job.completeness, requirement_count)
    if req_blockers and confidence == FitConfidence.HIGH:
        # A hard-requirement skill the candidate entirely lacks is a real
        # ceiling on how confident a "good fit" reading can be, independent
        # of the completeness-derived confidence.
        confidence = FitConfidence.MEDIUM

    explanation = (
        f"required={req_score:.0f} (w={weights['required_competencies']}), "
        f"preferred={pref_score:.0f} (w={weights['preferred_competencies']}), "
        f"experience={exp_score:.0f}, education={edu_score:.0f}, "
        f"domain={domain_score:.0f}, location/work_mode={location_score:.0f} "
        f"=> total={total:.1f}"
    )

    return FitScore(
        job_id=job.id,
        candidate_id=candidate.id,
        total=total,
        components=FitComponentScores(
            required_competencies=req_score,
            preferred_competencies=pref_score,
            experience_alignment=exp_score,
            education_alignment=edu_score,
            domain_alignment=domain_score,
            location_work_mode=location_score,
        ),
        matched_required_skills=req_matched,
        matched_preferred_skills=pref_matched,
        missing_required_skills=req_missing,
        missing_preferred_skills=pref_missing,
        weak_proficiency_skills=sorted(set(req_weak + pref_weak)),
        hard_blockers=req_blockers,
        confidence=confidence,
        explanation=explanation,
    )
