"""Portfolio Gap Solver.

Turns recurring market gaps (src/analysis/skill_gap.py) into a small number
of REUSABLE project recommendations (data/config/project_templates.yaml) —
deliberately not one project per job. A template is surfaced only when
enough of its trigger-skill bundle actually shows up as a recurring gap in
the current sample.
"""
from __future__ import annotations

from src.config.settings import load_project_templates_config
from src.models.analysis import SkillGapEntry
from src.models.enums import ProjectEffort
from src.models.recommendation import ProjectRecommendation


def generate_project_recommendations(skill_gaps: list[SkillGapEntry]) -> list[ProjectRecommendation]:
    gap_by_skill = {g.skill_id: g for g in skill_gaps}
    demanded_skills = {sid for sid, g in gap_by_skill.items() if g.required_count > 0 or g.preferred_count > 0}

    recommendations: list[ProjectRecommendation] = []
    for template in load_project_templates_config():
        trigger_skills: list[str] = template["trigger_skills"]
        overlap = [s for s in trigger_skills if s in demanded_skills]
        overlap_fraction = len(overlap) / len(trigger_skills) if trigger_skills else 0.0

        if overlap_fraction < template["min_trigger_overlap"]:
            continue

        relevant_job_ids: set[str] = set()
        total_required_mentions = 0
        for skill_id in overlap:
            gap = gap_by_skill[skill_id]
            relevant_job_ids.update(gap.example_job_ids)
            total_required_mentions += gap.required_count

        unlock_effect = (
            f"Directly addresses {len(overlap)}/{len(trigger_skills)} trigger skill(s) "
            f"({', '.join(overlap)}), which together appear as a required gap in "
            f"{total_required_mentions} job(s) in the current sample."
        )

        recommendations.append(
            ProjectRecommendation(
                id=template["id"],
                title=template["title"],
                rationale=template["rationale"].strip(),
                skills_demonstrated=template["skills_demonstrated"],
                effort=ProjectEffort(template["effort"]),
                estimated_hours_range=template.get("estimated_hours_range", ""),
                target_career_family_ids=template.get("target_career_family_ids", []),
                relevant_job_count=len(relevant_job_ids),
                expected_skill_unlock_effect=unlock_effect,
                suggested_deliverables=template.get("suggested_deliverables", []),
                recommended_github_artifacts=template.get("recommended_github_artifacts", []),
            )
        )

    recommendations.sort(key=lambda r: r.relevant_job_count, reverse=True)
    return recommendations
