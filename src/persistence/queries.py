"""Runnable analytical SQL against the SQLite dev database.

These mirror sql/analytical_queries.sql (written for the production
Postgres schema) closely enough to prove the same JOIN/CTE/window-function
patterns actually execute — SQLite (3.25+) supports the same window
function syntax Postgres does, so both queries below run unmodified logic,
just against the SQLite table set.
"""
from __future__ import annotations

import sqlite3

RANK_FIT_WITHIN_FAMILY_SQL = """
WITH ranked_fits AS (
    SELECT
        j.id AS job_id,
        j.title,
        j.company,
        cf.name AS career_family,
        fs.total AS fit_total,
        RANK() OVER (PARTITION BY jcf.family_id ORDER BY fs.total DESC) AS fit_rank
    FROM fit_scores fs
    JOIN jobs j ON j.id = fs.job_id
    JOIN job_career_families jcf ON jcf.job_id = j.id AND jcf.is_primary = 1
    JOIN career_families cf ON cf.id = jcf.family_id
)
SELECT * FROM ranked_fits WHERE fit_rank <= 5 ORDER BY career_family, fit_rank;
"""

MISSING_REQUIRED_SKILLS_SQL = """
SELECT
    s.id AS skill_id,
    s.name AS skill_name,
    s.category,
    COUNT(*) AS jobs_missing_this_required_skill
FROM job_skill_requirements jsr
JOIN jobs j ON j.id = jsr.job_id
JOIN skills s ON s.id = jsr.skill_id
LEFT JOIN candidate_skills cs
       ON cs.skill_id = jsr.skill_id
      AND cs.candidate_id = ?
      AND cs.proficiency <> 'none'
WHERE jsr.requirement_type = 'required'
  AND cs.skill_id IS NULL
GROUP BY s.id, s.name, s.category
HAVING COUNT(*) >= 1
ORDER BY jobs_missing_this_required_skill DESC;
"""


def rank_fit_within_family(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    conn.row_factory = sqlite3.Row
    return conn.execute(RANK_FIT_WITHIN_FAMILY_SQL).fetchall()


def missing_required_skills(conn: sqlite3.Connection, candidate_id: str = "primary_candidate") -> list[sqlite3.Row]:
    conn.row_factory = sqlite3.Row
    return conn.execute(MISSING_REQUIRED_SKILLS_SQL, (candidate_id,)).fetchall()
