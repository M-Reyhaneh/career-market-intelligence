# Power BI dashboard (secondary portfolio artifact)

The Streamlit app (`app/streamlit_app.py`) is the primary, working product.
This directory documents a recommended Power BI dashboard design over the
same data (`sql/schema.sql`) as a **secondary** portfolio artifact
demonstrating DAX / dimensional modeling / star-schema skills — one of
this candidate's explicit growth areas. No `.pbix` file is included: this
environment cannot run Power BI Desktop, and a fake/empty `.pbix` would be
worse than clear documentation of the intended design.

## Recommended star schema

```
                    ┌────────────────────┐
                    │   dim_career_family │
                    └─────────┬──────────┘
                              │
┌──────────────┐     ┌────────▼─────────┐     ┌──────────────┐
│  dim_source   │────▶│    fact_job      │◀────│  dim_skill    │
└──────────────┘     │  (one row per     │     └──────────────┘
                      │   discovered job) │            ▲
┌──────────────┐     └────────┬─────────┘            │
│  dim_date     │─────────────┘              ┌────────┴─────────┐
│ (first_seen)  │                            │ fact_job_skill    │
└──────────────┘                            │ (job × requirement)│
                                              └────────────────────┘
                    ┌────────────────────┐
                    │   fact_fit_score    │  (job × candidate)
                    └────────────────────┘
```

### Fact tables

**`fact_job`** — one row per job (grain: `job_id`)
- Foreign keys: `source_id`, `date_first_seen_id`, `primary_family_id`
- Measures base: `relevance_total`, `is_sufficiently_enriched` (0/1),
  `days_since_last_seen`

**`fact_job_skill`** — one row per (job, skill, requirement_type)
- Foreign keys: `job_id`, `skill_id`
- Attributes: `requirement_type`, `is_hard_requirement`, `is_candidate_gap` (0/1)

**`fact_fit_score`** — one row per (job, candidate)
- Foreign keys: `job_id`, `candidate_id`
- Measures base: `fit_total`, `required_competencies`, `preferred_competencies`,
  `experience_alignment`, `education_alignment`, `domain_alignment`,
  `location_work_mode`

### Dimension tables

- **`dim_career_family`** — id, name, description
- **`dim_source`** — id, name, domain, country
- **`dim_skill`** — id, name, category
- **`dim_date`** — standard date dimension (day/week/month/quarter/year) built
  from `first_seen_at` / `discovered_at`, enabling Power BI time intelligence

All of these map directly onto `sql/schema.sql` — `fact_job` ≈ `jobs`,
`fact_job_skill` ≈ `job_skill_requirements`, `fact_fit_score` ≈ `fit_scores`.

## Example DAX measures

```dax
Jobs Discovered :=
COUNTROWS ( fact_job )

Sufficiently Enriched Jobs :=
CALCULATE (
    COUNTROWS ( fact_job ),
    fact_job[is_sufficiently_enriched] = 1
)

Data Quality Coverage % :=
DIVIDE ( [Sufficiently Enriched Jobs], [Jobs Discovered] )

Median Current Fit :=
MEDIAN ( fact_fit_score[fit_total] )

High-Fit Job Count :=
CALCULATE (
    COUNTROWS ( fact_fit_score ),
    fact_fit_score[fit_total] >= 70
)

High-Fit Rate % :=
DIVIDE ( [High-Fit Job Count], COUNTROWS ( fact_fit_score ) )

-- Filter-context example: fit for the currently-filtered career family only
Fit Within Selected Family :=
CALCULATE (
    [Median Current Fit],
    TREATAS ( VALUES ( dim_career_family[id] ), fact_job[primary_family_id] )
)

-- Time intelligence: jobs discovered in the last 14 days vs. the 14 days before
Jobs Discovered Last 14d :=
CALCULATE (
    [Jobs Discovered],
    DATESINPERIOD ( dim_date[date], MAX ( dim_date[date] ), -14, DAY )
)

Jobs Discovered Momentum :=
VAR Last14 = [Jobs Discovered Last 14d]
VAR Prior14 =
    CALCULATE (
        [Jobs Discovered],
        DATESINPERIOD ( dim_date[date], MAX ( dim_date[date] ) - 14, -14, DAY )
    )
RETURN
    Last14 - Prior14

Recurring Skill Gap Rank :=
RANKX (
    ALL ( dim_skill[name] ),
    CALCULATE ( COUNTROWS ( fact_job_skill ), fact_job_skill[is_candidate_gap] = 1 ),
    ,
    DESC
)
```

## Suggested dashboard pages

1. **Market Overview** — job counts, completeness coverage, source/family
   distribution (mirrors the Streamlit *Market Overview* page).
2. **Fit & Recommendations** — fit distribution histogram, high-fit table
   with slicers by career family/source/location, mirrors *My Best Matches*.
3. **Skill Gap & Momentum** — top recurring gaps, a 14-day momentum measure
   using `dim_date` time intelligence.
4. **Career Path Comparison** — small-multiples of median fit / sample
   size per family, explicitly labeled with sample-size cards so no chart
   implies more market coverage than the data supports.

## Building it

1. Run `python scripts/run_sample_pipeline.py` to populate `data/dev.db` (SQLite).
2. In Power BI Desktop: Get Data → ODBC/SQLite connector (or export the
   relevant tables to CSV via `sqlite3 data/dev.db ".mode csv" ".output x.csv" "select * from jobs;"`
   for a zero-driver-install path) and load `jobs`, `job_skill_requirements`,
   `job_career_families`, `fit_scores`, `job_sources`, `career_families`, `skills`.
3. Build the star schema above via Power BI's Model view (mark `dim_date`
   as a date table), then add the measures.
