"""Tests for the tracked REAL market sample fixture and its loading/pipeline
path (src/collection/real_sample.py, src/pipeline.run_real_sample_pipeline).

These exercise a real, sanitized, tracked capture (see PROJECT_STATUS.md /
CLAUDE.md "No committed real job-posting text") — not synthetic fixture
data — so the assertions focus on structural guarantees (completeness
gating, no leaked full text, $0 / zero-live-call cost) rather than exact
scores, since real market data can legitimately change if the fixture is
ever refreshed.
"""
from __future__ import annotations

from src.collection.real_sample import load_real_sample_jobs
from src.models.enums import DataCompleteness
from src.pipeline import run_real_sample_pipeline


def test_load_real_sample_jobs_returns_every_captured_job():
    jobs, raw = load_real_sample_jobs()
    assert len(jobs) == raw["unique_jobs"] == len(raw["results"])
    assert len(jobs) >= 30


def test_pilot_jobs_are_sufficiently_enriched_with_real_requirements():
    jobs, raw = load_real_sample_jobs()
    pilot_ids = set(raw["pilot_job_ids"])
    assert 6 <= len(pilot_ids) <= 10  # per this milestone's "6-10 pilot jobs" scope

    pilot_jobs = {j.id: j for j in jobs if j.id in pilot_ids}
    assert set(pilot_jobs) == pilot_ids
    for job in pilot_jobs.values():
        assert job.completeness in (
            DataCompleteness.SUBSTANTIALLY_ENRICHED,
            DataCompleteness.FULL_REQUIREMENTS_AVAILABLE,
        )
        assert job.requirements  # real structured requirements, never empty
        assert job.enrichment_sources == ["tavily_extract_basic"]


def test_non_pilot_jobs_stay_discovery_only_or_partially_enriched():
    jobs, raw = load_real_sample_jobs()
    pilot_ids = set(raw["pilot_job_ids"])
    non_pilot = [j for j in jobs if j.id not in pilot_ids]
    assert non_pilot
    for job in non_pilot:
        assert job.completeness in (DataCompleteness.DISCOVERY_ONLY, DataCompleteness.PARTIALLY_ENRICHED)
        # Never fabricate structured requirements from a bare snippet.
        assert job.requirements == []


def test_no_full_job_posting_text_is_committed_in_the_fixture():
    """CLAUDE.md: 'No committed real job-posting text' — the pilot
    enrichment block must carry only DERIVED structured fields (short,
    capped evidence clips), never the raw extracted page text.
    """
    _, raw = load_real_sample_jobs()
    assert raw["pilot_enrichment"], "expected at least one pilot-enriched job in the fixture"
    for enrichment in raw["pilot_enrichment"].values():
        assert "full_text" not in enrichment
        assert "raw_content" not in enrichment
        for req in enrichment["requirements"]:
            assert len(req["evidence_text"]) <= 220
        assert len(enrichment.get("responsibilities_summary", "")) <= 220


def test_never_invents_required_level_in_real_pilot_data():
    _, raw = load_real_sample_jobs()
    for enrichment in raw["pilot_enrichment"].values():
        for req in enrichment["requirements"]:
            # The deterministic extractor never states a proficiency bar
            # the ad itself didn't state — real pilot data must honor that.
            assert req["required_level"] is None


def test_run_real_sample_pipeline_is_zero_cost_and_zero_live_calls():
    result = run_real_sample_pipeline()
    assert result.discovery_run.mode == "real_sample_fixture"
    assert result.discovery_run.web_searches_performed == 0
    assert result.discovery_run.cost.total_cost_usd == 0.0


def test_run_real_sample_pipeline_gates_fit_by_completeness():
    result = run_real_sample_pipeline()
    assert len(result.fit_scores) >= 6  # the pilot subset, at minimum
    for job in result.jobs:
        if job.id in result.fit_scores:
            assert job.completeness in (
                DataCompleteness.SUBSTANTIALLY_ENRICHED,
                DataCompleteness.FULL_REQUIREMENTS_AVAILABLE,
            )
        else:
            # A discovery-only/partially-enriched job (or one with no
            # structured requirements at all) must never get a fit score.
            assert job.completeness in (DataCompleteness.DISCOVERY_ONLY, DataCompleteness.PARTIALLY_ENRICHED) or not job.requirements


def test_real_sample_pipeline_reuses_the_same_scoring_as_sample_pipeline():
    """Not a parallel scoring implementation: achievable fit, skill gaps,
    apply classification, and project recommendations should all be
    populated using the exact same analysis modules as the offline sample
    pipeline (see src.pipeline._assemble_pipeline_result).
    """
    result = run_real_sample_pipeline()
    fit_job_ids = set(result.fit_scores)
    assert fit_job_ids <= set(result.near_term_fits)
    assert fit_job_ids <= set(result.apply_classifications)
    assert result.skill_gaps  # recurring real gaps across the enriched pilot
    assert all(g.total_jobs_considered <= len(result.jobs) for g in result.skill_gaps)


def test_real_sample_framed_as_sample_never_as_market_size():
    result = run_real_sample_pipeline()
    notes_lower = result.discovery_run.notes.lower()
    assert "real market sample" in notes_lower
    assert "not a census" in notes_lower
