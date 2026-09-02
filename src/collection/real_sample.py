"""Loader for the tracked REAL market sample fixture (not synthetic).

`data/fixtures/real_market_sample_*.json` is a sanitized, minimized
derivative of one live Tavily discovery pass (see PROJECT_STATUS.md) plus a
small compliant Tavily extract() enrichment pass over a handful of pilot
jobs. This module turns that fixture into `Job` objects reusing the exact
same discovery/enrichment building blocks as the fixture/mock/live path —
`FixtureDiscoveryProvider` for the raw discovered rows, `enrich_job()` for
the un-enriched majority — so this is genuinely the SAME pipeline logic,
never a parallel scoring path.

The pilot subset is NOT re-derived from raw text at load time (no full job
text is stored in the tracked fixture at all, only already-derived
structured fields — see CLAUDE.md "No committed real job-posting text").
Loading it is just constructing a `Job` directly from those stored fields.
"""
from __future__ import annotations

import json
from pathlib import Path

from src.collection.fixture_provider import FixtureDiscoveryProvider
from src.collection.queries import load_all_queries
from src.config.settings import REPO_ROOT
from src.extraction.pipeline import enrich_job
from src.models.enums import DataCompleteness, Proficiency, RequirementType, WorkMode
from src.models.job import DiscoveredJob, Job
from src.models.skill import JobSkillRequirement

DEFAULT_REAL_SAMPLE_PATH = REPO_ROOT / "data" / "fixtures" / "real_market_sample_20260902.json"


def load_real_sample_raw(path: Path | None = None) -> dict:
    with open(path or DEFAULT_REAL_SAMPLE_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _apply_pilot_enrichment(discovered: DiscoveredJob, enrichment: dict) -> Job:
    requirements = [
        JobSkillRequirement(
            skill_id=r["skill_id"],
            requirement_type=RequirementType(r["requirement_type"]),
            required_level=Proficiency(r["required_level"]) if r["required_level"] else None,
            is_hard_requirement=r["is_hard_requirement"],
            evidence_text=r["evidence_text"],
            confidence=r["confidence"],
        )
        for r in enrichment["requirements"]
    ]
    job = Job(
        **discovered.model_dump(),
        normalized_title=enrichment["normalized_title"],
        seniority=enrichment["seniority"],
        employment_type=enrichment["employment_type"],
        work_mode=WorkMode(enrichment["work_mode"]),
        domain=enrichment["domain"],
        experience_requirement_years=enrichment["experience_requirement_years"],
        education_requirement=enrichment["education_requirement"],
        responsibilities_summary=enrichment["responsibilities_summary"],
        requirements=requirements,
        completeness=DataCompleteness(enrichment["completeness"]),
        enrichment_sources=enrichment["enrichment_sources"],
    )
    return job


def load_real_sample_jobs(path: Path | None = None) -> tuple[list[Job], dict]:
    """Returns (jobs, raw_fixture_dict). `raw_fixture_dict` carries the
    capture-time metadata (query set, capture timestamp, sample sizes) used
    for the "real market sample, not a census" framing in the UI/report.
    """
    raw = load_real_sample_raw(path)
    provider = FixtureDiscoveryProvider(fixture_path=path or DEFAULT_REAL_SAMPLE_PATH)
    # All query ids actually referenced by this capture's `query_id` fields
    # are already covered by the core/expanded taxonomy in queries.yaml
    # (this fixture was captured by running exactly those queries live —
    # see PROJECT_STATUS.md); requesting the full taxonomy here just means
    # "return every row the fixture actually has", nothing is filtered out.
    discovery_result = provider.discover(load_all_queries())

    pilot_enrichment = raw.get("pilot_enrichment", {})
    jobs: list[Job] = [
        _apply_pilot_enrichment(dj, pilot_enrichment[dj.id]) if dj.id in pilot_enrichment else enrich_job(dj)
        for dj in discovery_result.jobs
    ]
    return jobs, raw
