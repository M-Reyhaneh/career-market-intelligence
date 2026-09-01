# Scoring

All weights/thresholds below live in `data/config/scoring.yaml` — this
document explains what they mean and why, the YAML is the source of truth
for current values.

## The three distinct scores (never collapsed)

| Score | Question | Module | Confidence-gated? |
|---|---|---|---|
| **Discovery Relevance** | Is this discovered result worth investigating? | `src/scoring/relevance.py` | No — always computable, even for a bare title |
| **Current Job Fit** | How competitive is the candidate *right now*? | `src/scoring/fit.py` | Yes — requires `partially_enriched`+ completeness AND ≥1 structured requirement |
| **Near-Term Achievable Fit** | How competitive could they become in ~1-3 months? | `src/analysis/achievable_fit.py` | Inherits Current Fit's confidence, further penalized by gap count |

## Discovery Relevance Score

Weighted sum of five components (weights in `discovery_relevance.weights`):

- **title_relevance** — does the title mention a recognized skill/tech term?
- **family_match** — the *actual* confidence from career-family classification
  (`src/scoring/families.py`) — never a constant. A title with no
  keyword/skill-hint overlap scores 0 here.
- **skill_keyword_overlap** — how many distinct known skills are mentioned
  in title+snippet.
- **domain_relevance** — is the source a recognized job board (Jobinja/
  Jobvision) vs. an unknown domain?
- **location_relevance** — does the location match a target location
  (Iran/Tehran/Remote)?

A configurable list of negative terms (`negative_terms`, e.g. "ویزیتور
حضوری") subtracts points, capped, so obviously irrelevant results (sales/
field-rep postings that leak into a search) don't crowd out real matches.

## Data completeness → Fit confidence

`src/scoring/completeness.py` maps a job's `DataCompleteness` tier to a
base `FitConfidence`, then downgrades it further if the number of actually
extracted structured requirement rows is low — a job labeled
`substantially_enriched` with only one parsed requirement is not really
medium-confidence. See `docs/data-quality.md` for the full completeness
model.

`compute_job_fit()` (`src/scoring/fit.py`) additionally refuses to return
a score at all when `job.requirements` is empty — even if completeness
would technically allow it — because scoring "required competencies"
against zero requirements would trivially read as a perfect 100% match.

## Current Job Fit — component weights

```
required_competencies   45%   — matched vs. missing REQUIRED skills, credit scaled by
                                 candidate proficiency vs. stated required_level (if any)
preferred_competencies  15%   — same, for PREFERRED skills
experience_alignment    15%   — candidate years vs. stated requirement (neutral if unstated)
education_alignment      5%   — candidate's highest degree vs. stated requirement (neutral if unstated)
domain_alignment        10%   — candidate.domain_strengths vs. job.domain (free-text, NOT skill-based —
                                 kept separate from skill matching so domain fit and skill fit never double-count)
location_work_mode      10%   — target locations / work-mode compatibility
```

**Never invents a required proficiency level.** If a posting says
"Required: SQL" with no stated bar, any real candidate proficiency in SQL
gets full credit for that requirement — the model does not assume
"advanced" was meant.

**Hard blockers.** A `REQUIRED` requirement flagged `is_hard_requirement`
that the candidate has zero proficiency in is surfaced as a hard blocker
and caps confidence at `MEDIUM` even if completeness alone would allow
`HIGH`.

Interpretation bands (`job_fit.thresholds`, configurable):
`≥70` realistic current match · `50-69` possible with limited gap · `<50`
significant gap.

## Skill Gap

`src/analysis/skill_gap.py` aggregates missing REQUIRED/PREFERRED skills
across every job that has ≥1 structured requirement (never snippet-only
jobs), tagging each recurring gap with which career families it shows up
in and example job ids.

## Skill Unlock — a simulation, not a guarantee

`src/analysis/skill_unlock.py` clones the candidate profile, sets one
missing skill to a configurable target proficiency (default: `working`),
and recomputes Current Job Fit for every job mentioning that skill. It
reports `solo_unlock_count` (jobs that cross the fit threshold from this
skill alone), `partial_help_count`, and average fit improvement. This is
explicitly framed as a simulation over the deterministic fit model — never
presented as "learning X guarantees Y outcome."

## Near-Term Achievable Fit

`src/analysis/achievable_fit.py` simulates the candidate closing *all*
learnable missing skills (the same mechanism as Skill Unlock, applied to
every missing skill at once) to get an `achievable_fit_high` ceiling, then
reports a more conservative `achievable_fit_low` (35% of the way there —
a deliberately cautious floor, not a midpoint estimate).

Two things explicitly are NOT treated as closable via a short project:

- **Multi-year experience requirements** (`experience_requirement_years ≥
  unrealistic_experience_years_threshold`, default 3) — flagged as an
  `unrealistic_blocker` and caps the achievable ceiling regardless of how
  many skills close.
- **Senior/lead/principal-level seniority** (keyword match on the job's
  inferred seniority) — same treatment.

Every result carries `key_assumptions` (hours/week, portfolio-credible
demonstration, etc.) in plain text — this is an estimate, not a
prediction, and is presented as such everywhere it's shown.

## Career Path Snapshot

Deliberately named *snapshot*, not "market opportunity score" — see
`docs/data-quality.md`. Aggregates median/average Current Fit, % of
high-fit jobs, median gap size, and median Achievable Fit per career
family, always alongside the raw sample size and a `sample_confidence`
(`low`/`medium`/`high` based on discovered-job count thresholds).

## Apply-Now vs. Build-First

`src/recommendations/apply_classifier.py` — a four-way, threshold-based,
fully explainable classification (`apply_build_logic` in scoring.yaml):
`apply_now` / `apply_and_build_concurrently` / `build_quick_proof_first` /
`longer_term`, driven by Current Fit and the count of missing REQUIRED
skills. Deliberately does not default to "build first" for every job —
a strong current fit is actionable immediately.
