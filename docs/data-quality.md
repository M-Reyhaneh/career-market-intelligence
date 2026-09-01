# Data quality

## Data completeness tiers

| Tier | Meaning | Can compute Current Job Fit? |
|---|---|---|
| `discovery_only` | We only know the job exists (title/URL, maybe a thin snippet) | No |
| `partially_enriched` | A richer snippet mentioning real skill terms, but no formal Required/Preferred structure | No (requirements list is still empty by design — see below) |
| `substantially_enriched` | Full text was available and deterministic extraction produced structured requirements | Yes |
| `full_requirements_available` | Full text + LLM-extraction pass produced ≥6 structured requirement rows | Yes, at highest confidence |

**Critical rule enforced in code, not just policy:** a snippet is never
parsed into structured `JobSkillRequirement` rows, even if it lists real
skill names — only text under an explicit Required:/Preferred: (or
Persian نیازمندی‌های الزامی:/مزیت محسوب می‌شود:) section is. This means a
`partially_enriched` job can genuinely have zero requirements, and
`compute_job_fit()` separately refuses to score any job with an empty
requirements list — so a "rich-looking" snippet can never accidentally
produce a misleadingly perfect fit score. See `src/extraction/deterministic.py`
and `src/scoring/fit.py`.

## Fit confidence

Confidence (`low`/`medium`/`high`) starts from the completeness tier, then
is downgraded if the actual number of extracted requirement rows is small,
and downgraded again to at most `medium` if the job has a hard-requirement
skill the candidate has zero proficiency in. See `src/scoring/completeness.py`
and `src/scoring/fit.py`.

## Activity / freshness

Every job carries `activity_status` (`confirmed_active` / `probably_active`
/ `unknown` / `closed`) plus `first_seen_at` / `last_seen_at` /
`published_at`. The *My Best Matches* page's composite ranking applies an
explicit freshness bonus/penalty (visible in an in-page expander) so a
stale search-index hit doesn't rank alongside a clearly fresh posting —
this is a ranking heuristic on that one page, never folded into the Fit
score itself.

## Sample, not census

Every market-facing number (Career Path Snapshot, Skill Gap frequencies,
"jobs discovered") is described in terms of *the current discovered
sample* — never as a claim about the actual size of the Iranian job
market. `CareerPathSnapshot` always carries `discovered_job_count`,
`sufficiently_enriched_count`, and a `sample_confidence` alongside any
composite figure; small samples are shown, never hidden. This applies
identically whether the underlying discovery ran in fixture, mock, or
live mode.

## Sample data disclaimer

The shipped `data/fixtures/discovery_results.json` and
`data/fixtures/enriched_descriptions.json` are **hand-built, synthetic**
datasets modeled on the *shape* of Jobinja/Jobvision listings (title,
company, snippet structure, bilingual phrasing patterns) — not scraped,
mirrored, or copied real postings. Company names are fabricated. This
keeps the repository safe to publish while still exercising every part of
the pipeline realistically. See `docs/data-sources.md` for the discovery
approach intended for live use.
