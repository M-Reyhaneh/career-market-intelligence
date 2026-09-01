#!/usr/bin/env python3
"""End-to-end offline sample pipeline.

Runs the full discovery -> normalization -> dedup -> relevance -> extraction
-> fit -> skill gap -> skill unlock -> career snapshot -> project
recommendations -> persistence flow against the shipped fixtures, with NO
external credentials required. This is the primary way to verify the
product works without spending any Anthropic API budget.

Usage:
    python scripts/run_sample_pipeline.py
    python scripts/run_sample_pipeline.py --no-persist
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config.settings import REPO_ROOT, get_settings  # noqa: E402
from src.pipeline import persist_pipeline_result, run_pipeline  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-persist", action="store_true", help="Skip writing to the SQLite dev database.")
    parser.add_argument("--db-path", default=None, help="Override the SQLite dev database path.")
    args = parser.parse_args()

    settings = get_settings()
    print(f"Settings: {settings.safe_repr()}")
    print("Running sample pipeline (discovery_mode=fixture, no network calls, $0 cost)...\n")

    result = run_pipeline(discovery_mode="fixture")

    print(result.discovery_run.summary_line())
    print()
    print(f"Jobs discovered:            {len(result.jobs)}")
    print(f"Relevant jobs (>=40 score): {len(result.relevant_jobs)}")
    print(f"Jobs with Current Fit:      {len(result.fit_scores)}")
    print(f"Vacancy groups:             {len(result.vacancy_groups)} "
          f"({sum(1 for m in result.vacancy_memberships if m.match_method != 'singleton')} cross-source matches)")
    print()

    print("Top 5 Career Path Snapshots by sample size:")
    for snap in result.career_snapshots[:5]:
        print(
            f"  - {snap.family_id:<28} discovered={snap.discovered_job_count:>3}  "
            f"enriched={snap.sufficiently_enriched_count:>2}  "
            f"median_fit={snap.median_current_fit}  confidence={snap.sample_confidence.value}"
        )
    print()

    print("Top 8 recurring skill gaps:")
    for gap in result.skill_gaps[:8]:
        print(f"  - {gap.skill_id:<22} required_in={gap.required_count:>2}  preferred_in={gap.preferred_count:>2}")
    print()

    print("Top Skill Unlock opportunities:")
    for unlock in result.skill_unlocks[:8]:
        print(
            f"  - {unlock.skill_id:<22} jobs_requiring={unlock.jobs_requiring_skill:>2}  "
            f"solo_unlock={unlock.solo_unlock_count:>2}  avg_fit_gain=+{unlock.average_fit_improvement:.1f}"
        )
    print()

    print("Project recommendations (Portfolio Gap Solver):")
    for rec in result.project_recommendations:
        print(f"  - [{rec.effort.value:<16}] {rec.title}  (targets {rec.relevant_job_count} sample job(s))")
    print()

    best = sorted(result.fit_scores.values(), key=lambda f: f.total, reverse=True)[:5]
    print("Top 5 current best matches:")
    for f in best:
        job = next(j for j in result.jobs if j.id == f.job_id)
        rec = result.apply_classifications[f.job_id]
        print(f"  - {job.title[:45]:<45} fit={f.total:>5.1f}  {rec.recommendation.value}")
    print()

    if not args.no_persist:
        db_path = args.db_path or (REPO_ROOT / "data" / "dev.db")
        persist_pipeline_result(result, db_path)
        print(f"Persisted pipeline output to: {db_path}")

    print("\nSample pipeline completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
