from __future__ import annotations

from src.pipeline import persist_pipeline_result, run_pipeline


def test_sample_pipeline_runs_end_to_end():
    result = run_pipeline(discovery_mode="fixture")

    assert result.discovery_run.mode == "fixture"
    assert len(result.jobs) > 0
    assert len(result.relevant_jobs) > 0
    assert len(result.fit_scores) > 0
    assert len(result.career_snapshots) > 0
    assert len(result.skill_gaps) >= 0  # may legitimately be empty in edge cases, but should not error
    assert isinstance(result.project_recommendations, list)


def test_pipeline_cost_is_zero_in_fixture_mode():
    result = run_pipeline(discovery_mode="fixture")
    cost = result.discovery_run.cost.total_cost_usd if result.discovery_run.cost else None
    assert cost == 0.0


def test_pipeline_never_shows_fit_for_discovery_only_jobs():
    result = run_pipeline(discovery_mode="fixture")
    for job in result.jobs:
        if job.completeness.value == "discovery_only":
            assert job.id not in result.fit_scores


def test_pipeline_persists_without_error(tmp_path):
    result = run_pipeline(discovery_mode="fixture")
    db_path = tmp_path / "e2e.db"
    persist_pipeline_result(result, db_path)
    assert db_path.exists()


def test_pipeline_apply_classifications_cover_all_fit_scores():
    result = run_pipeline(discovery_mode="fixture")
    assert set(result.apply_classifications.keys()) == set(result.fit_scores.keys())


def test_mock_discovery_mode_also_runs_end_to_end():
    result = run_pipeline(discovery_mode="mock")
    assert result.discovery_run.mode == "mock"
    assert len(result.jobs) > 0
