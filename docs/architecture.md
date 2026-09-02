# Architecture

## Why this shape

The product spec asks for nine distinct analytical questions (see README)
built on top of noisy, incomplete, sample-only job-market data, under a
hard $3 API budget, with zero paid calls required for local development.
That combination drove three structural decisions:

1. **Deterministic scoring first, LLM second.** Every score that drives a
   product decision (Discovery Relevance, Current Job Fit, Skill Gap,
   Skill Unlock, Near-Term Achievable Fit, Career Path Snapshot,
   Apply-Now/Build-First) is computed from structured data with explicit,
   configurable weights (`data/config/scoring.yaml`). An LLM is only ever
   used for a narrow, optional, budget-guarded *extraction* step
   (`src/extraction/llm_extraction.py`) that turns free text into the same
   structured fields deterministic extraction already produces — never as
   a black-box scorer. This is what makes every number on every Streamlit
   page explainable, and what makes the whole product runnable and
   testable at $0.

2. **Provider/adapter isolation for discovery.** `src/collection` defines
   one `DiscoveryProvider` interface with four implementations —
   `FixtureDiscoveryProvider`, `MockDiscoveryProvider`,
   `TavilyDiscoveryProvider` (default live provider), and
   `AnthropicWebSearchDiscoveryProvider` (optional) — selected by
   `DISCOVERY_MODE` + `DISCOVERY_PROVIDER` (`src/collection/factory.py`).
   The rest of the pipeline (`src/pipeline.py`) never imports a specific
   provider. This is what lets the entire product be built, tested, and
   demoed without any paid API key, and lets a Tavily (or Anthropic) key
   flip one env var instead of requiring code changes.

3. **Provenance and information-quality are first-class data, not an
   afterthought.** A `DiscoveredJob` records how/when/where it was found;
   a `Job` adds a `completeness` tier and `confidence` gating so a bare
   search snippet is structurally incapable of producing a "precise" Job
   Fit score (see `docs/data-quality.md`). This is enforced in code
   (`src/scoring/completeness.py`, guards in `src/scoring/fit.py`), not
   just documentation.

## Module map

```
src/
  config/          .env + YAML config loading (single source of truth for weights/taxonomies)
  models/          Pydantic domain models (Job, CandidateProfile, FitScore, ...)
  normalization/    Persian/English text + skill-alias normalization
  collection/       Discovery provider interface + fixture/mock/live implementations + real_sample.py (tracked real-market fixture loader)
  extraction/       Deterministic + optional LLM structured requirement extraction
  scoring/          Discovery Relevance, completeness/confidence, Career-family classification, Current Job Fit
  analysis/         Skill Gap, Skill Unlock, Near-Term Achievable Fit, Career Path Snapshot, dedup
  recommendations/  Apply-Now/Build-First classifier, Portfolio Gap Solver
  persistence/      SQLite dev repository + runnable analytical SQL
  pipeline.py        Orchestrates the full flow end-to-end (used by scripts/ and the Streamlit app); run_real_sample_pipeline() replays the tracked real-market fixture through the identical scoring/analysis logic
  utils/            Budget guard / cost tracking

app/                Streamlit UI (9 pages, see README)
scripts/            run_sample_pipeline.py (offline E2E), test_live_discovery.py (first live milestone)
data/config/        YAML taxonomies + weights (skills, career families, queries, scoring, project templates)
data/fixtures/       Synthetic discovery + enrichment + API-response-shape fixtures
data/sample/          Sample candidate profile
sql/                 PostgreSQL-target schema + analytical queries (JOINs, CTEs, window functions)
tests/               pytest suite (~100 tests)
```

## Pipeline flow

```mermaid
flowchart TD
    A[Discovery queries<br/>CORE default, EXPANDED opt-in] --> B{DiscoveryProvider}
    B -->|fixture, $0| C[FixtureDiscoveryProvider]
    B -->|mock, $0| D[MockDiscoveryProvider]
    B -->|live, default| E[TavilyDiscoveryProvider]
    B -->|live, optional| E2[AnthropicWebSearchDiscoveryProvider]
    C --> F[Cross-query dedup<br/>merge_duplicate_jobs]
    D --> F
    E --> F
    E2 --> F
    F --> FJ[DiscoveredJob list]
    FJ --> G[Normalization<br/>Persian/English text + skill aliases]
    G --> H[Deduplication<br/>vacancy_groups]
    G --> I[Extraction<br/>deterministic + optional LLM]
    I --> J[Job: requirements + completeness tier]
    J --> K[Discovery Relevance Score]
    J --> L[Career-family classification]
    J --> M{Completeness sufficient?}
    M -->|no| N[Relevance-only, no Fit shown]
    M -->|yes| O[Current Job Fit]
    O --> P[Skill Gap aggregation]
    O --> Q[Skill Unlock simulation]
    O --> R[Near-Term Achievable Fit]
    O --> S[Apply-Now / Build-First]
    P --> T[Portfolio Gap Solver]
    L --> U[Career Path Snapshot]
    R --> U
    H --> V[(SQLite dev DB)]
    O --> V
    K --> V
    J --> V
```

## Persistence

The production-target schema (`sql/schema.sql`) is PostgreSQL, chosen
because the domain genuinely benefits from relational integrity
(many-to-many career-family classification, requirement rows per job,
vacancy grouping) and because analytical SQL — joins, CTEs, window
functions — is an explicit deliverable of this project (see
`sql/analytical_queries.sql`).

Requiring a running PostgreSQL server for local development or grading
would work against the "must actually run" completion criteria, though, so
`src/persistence/sqlite_repository.py` (via `src/persistence/repository.py`)
mirrors the same table/column names in SQLite with zero setup. SQLite 3.25+
(bundled with Python) supports the same window-function syntax, so
`src/persistence/queries.py` runs real `RANK() OVER (PARTITION BY ...)`
and anti-join aggregation queries against it — not a toy subset.

## Streamlit app

One entry point (`app/streamlit_app.py`) + 9 pages under `app/pages/`,
sharing a single cached pipeline result (`app/common.py:load_pipeline_result`)
so every page reads consistent, already-computed data instead of
re-running scoring per click. See the README for the page list and what
each answers.

A sidebar "Data source" toggle (Sample/synthetic vs. Real market sample)
lets every page switch between `run_pipeline(discovery_mode="fixture")`
and `run_real_sample_pipeline()`. The choice is held in a process-wide
`st.cache_resource` singleton (`app/common.py:_data_source_state`) rather
than `st.session_state`: Streamlit's folder-based multipage navigation
does a full browser navigation per sidebar click, which starts a fresh
session and would otherwise drop the selection between pages.
