# AI Career Market Intelligence & Job Fit Engine

> An AI-driven career preparation engine that turns job-market demand into
> personalized job matching, skill priorities, near-term career targets,
> and portfolio project recommendations. **Not another job scraper** — the
> value is market data → personalization → skill prioritization → career
> decision support → portfolio action.

Runs entirely offline against sample/fixture data by default — **$0 cost,
no API key required.** Live discovery uses the **Tavily Search API** by
default (free-tier key, no paid Anthropic/LLM access required for the
core product) — see [Live API status](#live-api-status) below. An
optional Anthropic Web Search provider remains available but is never
required.

## The problem

Job search for a technically strong, career-transitioning candidate is
usually a manual, unstructured slog: browse a few job boards, skim
postings, guess whether you're competitive, guess what to learn next. This
project turns that into a repeatable pipeline that answers nine concrete
questions:

1. What relevant jobs currently exist?
2. Which roles fit the candidate right now?
3. What skills are repeatedly missing?
4. Which missing skills would unlock the largest number of relevant opportunities?
5. Which career paths currently have the strongest combination of fit, availability, and accessibility?
6. What could the candidate realistically become competitive for within ~1-3 months of focused preparation?
7. What should the candidate learn next?
8. What portfolio project would demonstrate the highest-value missing skills?
9. Which specific jobs should be prioritized?

## Screenshots

*(Genuinely captured from the running Streamlit app against the shipped sample data — not mockups.)*

| Home | Job Detail | Career Path Comparison |
|---|---|---|
| ![Home](docs/screenshots/market_overview_home.png) | ![Job Detail](docs/screenshots/job_detail.png) | ![Career Path Comparison](docs/screenshots/career_path_comparison.png) |

## Architecture

```mermaid
flowchart LR
    Q[Query taxonomy<br/>data/config/queries.yaml] --> P{Discovery Provider}
    P -->|fixture $0| J1[DiscoveredJob]
    P -->|mock $0| J1
    P -->|live, budget-guarded| J1
    J1 --> N[Normalize + classify<br/>Persian/English, career family]
    N --> D[Dedup → vacancy groups]
    N --> X[Extract requirements<br/>deterministic, optional LLM]
    X --> C{Completeness sufficient?}
    C -->|no| R0[Discovery Relevance only]
    C -->|yes| F[Current Job Fit]
    F --> G[Skill Gap]
    F --> U[Skill Unlock simulation]
    F --> A[Near-Term Achievable Fit]
    F --> AP[Apply-Now / Build-First]
    G --> PR[Portfolio Gap Solver]
    N --> S[Career Path Snapshot]
    A --> S
    F --> DB[(SQLite dev DB /<br/>Postgres-ready schema)]
```

Full detail in [`docs/architecture.md`](docs/architecture.md). Key design
decisions and why, in [`docs/decisions.md`](docs/decisions.md).

## Scoring concepts (kept deliberately distinct)

- **Discovery Relevance Score** — is this discovered result worth
  investigating? Deterministic, explainable, separate from Fit.
- **Current Job Fit** — how competitive is the candidate *right now*?
  Component-weighted (required/preferred skills, experience, education,
  domain, location/work-mode), never a bare LLM 0-100 rating, and only
  computed when data completeness is actually sufficient.
- **Near-Term Achievable Fit** — how competitive could the candidate
  become in ~1-3 months of focused preparation? An explainable estimate,
  not a prediction — multi-year experience and senior-level requirements
  are treated as real blockers a short project can't remove.
- **Skill Unlock** — a *simulation*: what happens to fit across the
  sample if the candidate acquires one specific missing skill? Used to
  prioritize learning, never presented as causal certainty.
- **Career Path Snapshot** — a current-*sample* comparison across career
  families, always shown with sample size and confidence — never framed
  as a market-size claim.

Full detail: [`docs/scoring.md`](docs/scoring.md) ·
[`docs/data-quality.md`](docs/data-quality.md).

## Portfolio Gap Solver

Turns recurring market gaps into a small number of *reusable* project
recommendations (never one project per job): `JOB REQUIREMENTS → recurring
skill bundles → candidate gaps → project idea → skills demonstrated → jobs
potentially unlocked`. Six curated templates in
[`data/config/project_templates.yaml`](data/config/project_templates.yaml),
each tagged Quick Proof (~4-8h) / Micro Project (~1-3 days) / Flagship
(~1-2 weeks) with concrete suggested deliverables and GitHub artifacts.

## Technology stack

Python · Pydantic (typed domain models) · PyYAML (config-driven weights/
taxonomies) · pandas · Streamlit (UI) · SQLite (dev persistence, mirrors a
PostgreSQL-target schema) · Tavily Search API (default live discovery, no
paid LLM required) · Anthropic SDK (optional alternate discovery provider
+ optional structured extraction) · pytest.

## Installation

```bash
git clone <this-repo>
cd career-market-intelligence
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # optional — defaults already work with $0 cost
```

## Run the sample pipeline (offline, $0 cost)

```bash
python scripts/run_sample_pipeline.py
```

Runs the full discovery → normalization → dedup → relevance → extraction →
fit → skill gap → skill unlock → career snapshot → project recommendations
→ SQLite persistence flow against shipped fixtures and prints a report.

## Run the Streamlit app

```bash
streamlit run app/streamlit_app.py
```

Pages: **Market Overview** · **Job Explorer** · **My Best Matches** ·
**Job Detail** · **Career Path Comparison** · **Skill Gap** · **Skill
Unlock** · **Project Recommendations** · **Data Quality / About**.

Every page has a sidebar **Data source** toggle — **Sample / synthetic
data** (default, offline fixtures) or **Real market sample (Tavily)** (a
tracked, sanitized real discovery + enrichment capture, still $0 cost and
zero live calls to view). See [Real market sample results](#real-market-sample-results-2026-09-02).

## Live API status

**Tavily is the default live discovery provider** (`DISCOVERY_PROVIDER=
tavily`) and requires no paid Anthropic/LLM access — only a free-tier
`TAVILY_API_KEY`. The adapter (`src/collection/tavily_provider.py`) is
fully implemented and validated **both offline** (parser + cross-query
dedup unit-tested against a hand-built fixture —
`data/fixtures/tavily_search_response_sample.json`,
`tests/test_tavily_provider_parser.py`) **and live**: the 8-query
first-live-test set has been run successfully (40 raw results, 39 unique
jobs, 15 relevant), and a follow-up session enriched 8 of those jobs with
a real Tavily `extract()` call and built a tracked, sanitized real-market
sample fixture — see [Real market sample results](#real-market-sample-results-2026-09-02)
below and `docs/data-sources.md`.

**To repeat the live validation** (not required — a sanitized capture is
already tracked in `data/fixtures/real_market_sample_20260902.json`):

```bash
# 1. Add your key
cp .env.example .env
echo 'TAVILY_API_KEY=tvly-...' >> .env

# 2. Run the first live milestone (exactly 8 queries, budget-guarded)
python scripts/test_live_discovery.py
```

This runs only the 8-query `first_live_test_query_ids` set (متخصص هوش
مصنوعی، کارشناس هوش مصنوعی، AI Engineer، Data Scientist، تحلیلگر داده،
Data Analyst، کارشناس هوش تجاری، Machine Learning Engineer) against
Jobinja/Jobvision with `search_depth="basic"` and `MAX_SEARCH_RESULTS=5`,
scores relevance, prints a per-query + query-efficiency report, and saves
a sanitized capture to the gitignored `data/live_captures/` — it does
**not** automatically trigger LLM extraction, EXPANDED-tier queries, or
any other downstream processing. If the real response shape differs from
what the parser assumes, `parse_tavily_response()` in
`src/collection/tavily_provider.py` (and its fixture) is the one place to
update.

The optional Anthropic Web Search provider (`DISCOVERY_PROVIDER=
anthropic`) remains implemented but likewise not yet live-validated —
see `src/collection/anthropic_provider.py`.

## Real market sample results (2026-09-02)

A real, non-synthetic discovery + enrichment pilot — sanitized and tracked
at `data/fixtures/real_market_sample_20260902.json` (see
`docs/data-quality.md` for exactly what is/isn't stored). Toggle "Real
market sample (Tavily)" in the Streamlit app's sidebar to explore it
(**$0 cost, no live calls** — it replays this tracked capture).

> **Real discovery pilot:** 39 unique jobs discovered (8 live Tavily
> queries, Jobinja + Jobvision), 14 relevant (Discovery Relevance ≥ 40).
> **Enriched enough for fit analysis:** 8 jobs (one real Tavily
> `extract()` call). **Current high-fit jobs (≥70):** AI Engineer — Speech
> & Audio ML at ZharfaTech (83.5, apply now), Data Analyst at Neshatrokh
> (74.5, apply now). **Top recurring real skill gaps within this sample:**
> `nlp`, `etl`, `kubernetes`, `mysql`. **Highest-value skill-unlock
> candidate:** closing the `kubernetes`/MLOps-shaped gap, recurring across
> 4 of the 8 enriched jobs. **Example portfolio recommendation:** an MLOps
> Model Deployment Pipeline (CI/CD + containerized serving) — directly
> targets that recurring gap rather than one bespoke project per job.

All figures above are phrased as *within the current real discovered
sample* — never a claim about the Iranian job market's actual size. See
`PROJECT_STATUS.md` for the full per-job fit table, and
`docs/data-sources.md` for exactly how this pilot was captured (query set,
selection criteria, Tavily credit usage).

## Cost-aware design

- Total project budget target: **~$3**.
- `src/utils/cost_guard.py` enforces `MAX_WEB_SEARCH_USES`,
  `MAX_LLM_CALLS_PER_RUN`, and `MAX_JOBS_FOR_LLM_EXTRACTION`, and raises
  *before* a call that would exceed `PROJECT_API_BUDGET_USD` — never after.
- Development workflow: live search once → save a sanitized result →
  develop entirely offline → live-validate again only when necessary.
- When token/search usage is genuinely unavailable (fixture/mock mode),
  cost is reported as `unavailable`, never fabricated as `$0.00` unless it
  actually is zero.

## Testing

```bash
python -m pytest -q
```

~138 tests covering: Persian/ZWNJ/alias normalization, skill-taxonomy
matching, career-family classification (including that it is
evidence-based, never query-based), Discovery Relevance components,
data-completeness gating, Current Job Fit (incl. hard requirements, never
inventing a required level), Persian/English required-vs-preferred phrase
detection (including line-level cues overriding a section's default, and
real-full-page-extraction edge cases — bare headers, marketing-prose
boundaries, dash-collapsed experience ranges), Skill Gap aggregation,
Skill Unlock simulation, Near-Term Achievable Fit assumptions/blockers,
cross-source deduplication, cross-query deduplication (Tavily), Portfolio
Gap Solver bundle logic, Apply-Now/Build-First classification, fixture
parsing (deterministic extraction + Tavily response shape + Anthropic
response shape + LLM extraction response shape), the real-market-sample
fixture (completeness gating, no committed full posting text, $0/zero-
live-call replay), the Streamlit Sample/Real dispatch logic, the budget
guard, SQLite persistence (including a live `RANK() OVER (...)`
window-function query), and a full offline end-to-end pipeline run.

## Limitations

- Sample-mode data is synthetic — see [`docs/data-quality.md`](docs/data-quality.md).
- The real market sample (`data/fixtures/real_market_sample_20260902.json`)
  is real but small: one day's, one 8-query capture, 8 of 39 jobs enriched
  — see [Real market sample results](#real-market-sample-results-2026-09-02).
- Discovery, even live, is a sample of a search index, not a census of the
  Iranian job market — no number here should be read as a market-size claim.
- Current/Achievable Fit are explainable estimates over structured data,
  not a guarantee of interview or hiring outcomes.
- Career-family classification and requirement extraction are
  deterministic heuristics; they will occasionally miscategorize or miss
  a nuance a human reader would catch.

## Ethical / data-source considerations

No direct scraping of Jobinja/Jobvision. Discovery is designed around
public indexed search (Tavily by default, optionally Anthropic Web
Search) and permitted sources — see
[`docs/data-sources.md`](docs/data-sources.md). No real job-posting text
is committed to this repository; sample data is synthetic and clearly
labeled. Secrets are never committed (`.env` is gitignored;
`Settings.safe_repr()` never prints a raw API key for either provider).

## Roadmap

- Validate the live Web Search adapter against a real response; update
  the parser/fixture if the documented shape differs.
- Add company career-page enrichment for shortlisted jobs.
- Add more sources beyond Jobinja/Jobvision via the existing provider
  interface.
- Expand the career-family taxonomy from recurring discovered patterns
  (the architecture already supports this — see `data/config/career_families.yaml`).
- Build the Power BI dashboard from the documented star schema (`dashboard/README.md`).

## Documentation index

- [`docs/architecture.md`](docs/architecture.md) — module map, pipeline diagram, why this shape
- [`docs/decisions.md`](docs/decisions.md) — architecture decisions and alternatives considered
- [`docs/scoring.md`](docs/scoring.md) — every score explained
- [`docs/data-quality.md`](docs/data-quality.md) — completeness tiers, confidence, sample-not-census
- [`docs/data-sources.md`](docs/data-sources.md) — discovery approach, provenance, ethics
- [`dashboard/README.md`](dashboard/README.md) — Power BI star schema + DAX (secondary artifact)
- [`CLAUDE.md`](CLAUDE.md) — stable project rules for future Claude Code sessions
