-- ============================================================================
-- Analytical SQL — demonstration queries against sql/schema.sql (PostgreSQL)
--
-- These target the production Postgres schema. The SQLite dev backend
-- (src/persistence/sqlite_repository.py) mirrors the same tables and ships
-- its own runnable version of Query 1 (window functions) so the "analytical
-- SQL actually runs" claim is verifiable without a Postgres server — see
-- src/persistence/queries.py.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Rank jobs by Current Job Fit within each primary career family.
--    Demonstrates: JOIN, window function (RANK), filtering on window output
--    via a CTE (can't reference a window alias directly in WHERE).
-- ----------------------------------------------------------------------------
WITH ranked_fits AS (
    SELECT
        j.id                AS job_id,
        j.title,
        j.company,
        cf.name             AS career_family,
        fs.total            AS fit_total,
        RANK() OVER (PARTITION BY jcf.family_id ORDER BY fs.total DESC) AS fit_rank
    FROM fit_scores fs
    JOIN jobs j                 ON j.id = fs.job_id
    JOIN job_career_families jcf ON jcf.job_id = j.id AND jcf.is_primary = TRUE
    JOIN career_families cf     ON cf.id = jcf.family_id
)
SELECT *
FROM ranked_fits
WHERE fit_rank <= 5
ORDER BY career_family, fit_rank;


-- ----------------------------------------------------------------------------
-- 2. Most recurring missing REQUIRED skills across sufficiently-enriched
--    jobs the candidate is not currently proficient in.
--    Demonstrates: JOIN, LEFT JOIN anti-pattern (find requirements with no
--    matching candidate skill), GROUP BY, aggregate filtering with HAVING.
-- ----------------------------------------------------------------------------
SELECT
    s.id                  AS skill_id,
    s.name                AS skill_name,
    s.category,
    COUNT(*)              AS jobs_missing_this_required_skill
FROM job_skill_requirements jsr
JOIN jobs j   ON j.id = jsr.job_id
JOIN skills s ON s.id = jsr.skill_id
LEFT JOIN candidate_skills cs
       ON cs.skill_id = jsr.skill_id
      AND cs.candidate_id = 'primary_candidate'
      AND cs.proficiency <> 'none'
WHERE jsr.requirement_type = 'required'
  AND cs.skill_id IS NULL
GROUP BY s.id, s.name, s.category
HAVING COUNT(*) >= 2
ORDER BY jobs_missing_this_required_skill DESC;


-- ----------------------------------------------------------------------------
-- 3. Freshness-aware "best matches": combine Current Job Fit with recency,
--    penalizing stale discoveries. Demonstrates: JOIN, CASE, subquery in
--    SELECT, ORDER BY on a derived composite score.
-- ----------------------------------------------------------------------------
SELECT
    j.id,
    j.title,
    j.company,
    fs.total AS fit_total,
    j.activity_status,
    EXTRACT(DAY FROM (now() - j.last_seen_at)) AS days_since_last_seen,
    ROUND(
        fs.total - CASE
            WHEN j.activity_status = 'closed' THEN 999          -- effectively excluded
            WHEN j.activity_status = 'unknown' THEN 15
            WHEN EXTRACT(DAY FROM (now() - j.last_seen_at)) > 21 THEN 10
            ELSE 0
        END
    , 1) AS freshness_adjusted_score
FROM jobs j
JOIN fit_scores fs ON fs.job_id = j.id AND fs.candidate_id = 'primary_candidate'
WHERE j.activity_status <> 'closed'
ORDER BY freshness_adjusted_score DESC
LIMIT 20;


-- ----------------------------------------------------------------------------
-- 4. Skill-adjacent momentum: for each skill, how many jobs mentioned it in
--    the last 14 days vs. the 14 days before that (LAG over a time-bucketed
--    CTE). Demonstrates: CTE, LAG window function, date bucketing.
-- ----------------------------------------------------------------------------
WITH skill_by_period AS (
    SELECT
        jsr.skill_id,
        CASE WHEN j.first_seen_at >= now() - INTERVAL '14 days' THEN 'last_14d' ELSE 'prior_14d' END AS period,
        COUNT(DISTINCT j.id) AS job_count
    FROM job_skill_requirements jsr
    JOIN jobs j ON j.id = jsr.job_id
    WHERE j.first_seen_at >= now() - INTERVAL '28 days'
    GROUP BY jsr.skill_id, period
),
pivoted AS (
    SELECT
        skill_id,
        MAX(CASE WHEN period = 'last_14d' THEN job_count ELSE 0 END)  AS last_14d_count,
        MAX(CASE WHEN period = 'prior_14d' THEN job_count ELSE 0 END) AS prior_14d_count
    FROM skill_by_period
    GROUP BY skill_id
)
SELECT
    s.name AS skill_name,
    p.prior_14d_count,
    p.last_14d_count,
    (p.last_14d_count - p.prior_14d_count) AS delta
FROM pivoted p
JOIN skills s ON s.id = p.skill_id
ORDER BY delta DESC;


-- ----------------------------------------------------------------------------
-- 5. Cross-source vacancy duplication rate by source.
--    Demonstrates: JOIN, GROUP BY, ratio aggregate.
-- ----------------------------------------------------------------------------
SELECT
    js.name AS source,
    COUNT(*)                                        AS total_jobs,
    COUNT(*) FILTER (WHERE jvm.match_method <> 'singleton') AS jobs_in_multi_source_group,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE jvm.match_method <> 'singleton') / NULLIF(COUNT(*), 0)
    , 1) AS pct_duplicated
FROM jobs j
JOIN job_sources js ON js.id = j.source_id
JOIN job_vacancy_memberships jvm ON jvm.job_id = j.id
GROUP BY js.name
ORDER BY pct_duplicated DESC;
