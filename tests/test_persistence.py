from __future__ import annotations

from src.analysis.dedup import deduplicate_jobs
from src.config.settings import load_career_families_config, load_queries_config, load_skills_config
from src.persistence.queries import missing_required_skills, rank_fit_within_family
from src.persistence.repository import SQLiteRepository
from src.scoring.families import classify_job_career_families
from src.scoring.fit import compute_job_fit


def test_save_and_count_jobs(tmp_path, job_factory, minimal_candidate):
    db_path = tmp_path / "test.db"
    job = job_factory(id="p1")
    repo = SQLiteRepository(db_path)
    repo.upsert_job_sources(load_queries_config()["sources"])
    repo.upsert_career_families(load_career_families_config())
    repo.upsert_skills(load_skills_config())
    repo.save_candidate(minimal_candidate)
    repo.save_vacancy_groups([])
    repo.save_jobs([job])
    assert repo.count_rows("jobs") == 1
    assert repo.count_rows("job_skill_requirements") == len(job.requirements)
    repo.close()


def test_fit_score_round_trip_and_window_function_query(tmp_path, job_factory, minimal_candidate):
    db_path = tmp_path / "test2.db"
    job = job_factory(id="p2")
    fit = compute_job_fit(job, minimal_candidate)
    assert fit is not None
    families = classify_job_career_families(job.id, job.title, f"{job.title} {job.snippet}")

    repo = SQLiteRepository(db_path)
    repo.upsert_job_sources(load_queries_config()["sources"])
    repo.upsert_career_families(load_career_families_config())
    repo.upsert_skills(load_skills_config())
    repo.save_candidate(minimal_candidate)
    repo.save_vacancy_groups([])
    repo.save_jobs([job])
    repo.save_job_career_families(families)
    repo.save_fit_scores([fit])

    rows = rank_fit_within_family(repo.conn)
    assert any(r["job_id"] == "p2" for r in rows)
    repo.close()


def test_missing_required_skills_query_reflects_gap(tmp_path, job_factory, minimal_candidate):
    db_path = tmp_path / "test3.db"
    job = job_factory(id="p3")  # includes power_bi as preferred; docker/kubernetes not in default fixture
    repo = SQLiteRepository(db_path)
    repo.upsert_job_sources(load_queries_config()["sources"])
    repo.upsert_career_families(load_career_families_config())
    repo.upsert_skills(load_skills_config())
    repo.save_candidate(minimal_candidate)
    repo.save_vacancy_groups([])
    repo.save_jobs([job])

    rows = missing_required_skills(repo.conn, candidate_id=minimal_candidate.id)
    row_skill_ids = {r["skill_id"] for r in rows}
    # minimal_candidate has python/sql/machine_learning; job's required set is
    # python + sql (both known) so nothing required should be missing here.
    assert "python" not in row_skill_ids
    repo.close()


def test_vacancy_group_foreign_key_ordering(tmp_path, job_factory, minimal_candidate):
    db_path = tmp_path / "test4.db"
    j1 = job_factory(id="p4", company="Acme", title="Data Scientist")
    j2 = job_factory(id="p5", company="Acme", title="Data Scientist")
    groups, memberships = deduplicate_jobs([j1, j2])
    for job in (j1, j2):
        job.vacancy_group_id = next(m.vacancy_group_id for m in memberships if m.job_id == job.id)

    repo = SQLiteRepository(db_path)
    repo.upsert_job_sources(load_queries_config()["sources"])
    repo.upsert_skills(load_skills_config())
    repo.save_vacancy_groups(groups)
    repo.save_jobs([j1, j2])
    repo.save_vacancy_memberships(memberships)
    assert repo.count_rows("job_vacancy_memberships") == 2
    repo.close()
