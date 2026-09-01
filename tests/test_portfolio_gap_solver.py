from __future__ import annotations

from src.models.analysis import SkillGapEntry
from src.recommendations.portfolio_gap_solver import generate_project_recommendations


def test_triggers_template_when_bundle_recurs():
    gaps = [
        SkillGapEntry(skill_id="fastapi", required_count=3, total_jobs_considered=10, example_job_ids=["j1", "j2"]),
        SkillGapEntry(skill_id="docker", required_count=2, total_jobs_considered=10, example_job_ids=["j1"]),
        SkillGapEntry(skill_id="llm_api_integration", required_count=2, total_jobs_considered=10, example_job_ids=["j2"]),
    ]
    recs = generate_project_recommendations(gaps)
    assert any(r.id == "llm_service_fastapi_docker" for r in recs)


def test_does_not_trigger_template_with_no_overlap():
    gaps = [SkillGapEntry(skill_id="excel", required_count=1, total_jobs_considered=5)]
    recs = generate_project_recommendations(gaps)
    assert recs == []


def test_recommendations_are_reusable_bundles_not_one_per_job():
    gaps = [
        SkillGapEntry(skill_id="sql", required_count=5, total_jobs_considered=10, example_job_ids=[f"j{i}" for i in range(5)]),
        SkillGapEntry(skill_id="sql_window_functions", required_count=4, total_jobs_considered=10, example_job_ids=["j0", "j1"]),
        SkillGapEntry(skill_id="sql_cte", required_count=3, total_jobs_considered=10, example_job_ids=["j0"]),
    ]
    recs = generate_project_recommendations(gaps)
    # One recommendation should cover multiple jobs, not a 1:1 job->project mapping.
    sql_rec = next(r for r in recs if r.id == "analytical_sql_project")
    assert sql_rec.relevant_job_count > 1


def test_recommendation_has_required_fields():
    gaps = [
        SkillGapEntry(skill_id="power_bi", required_count=3, total_jobs_considered=10, example_job_ids=["j1"]),
        SkillGapEntry(skill_id="dax", required_count=2, total_jobs_considered=10, example_job_ids=["j1"]),
    ]
    recs = generate_project_recommendations(gaps)
    rec = next(r for r in recs if r.id == "power_bi_star_schema_dashboard")
    assert rec.title
    assert rec.skills_demonstrated
    assert rec.suggested_deliverables
    assert rec.recommended_github_artifacts
