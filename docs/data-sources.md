# Data sources & discovery approach

## Primary market and platforms

Initial focus: **Iran**, primarily **Jobinja** (jobinja.ir) and
**Jobvision** (jobvision.ir), with the source interface
(`src/models/job.py:JobSource`, `data/config/queries.yaml:sources`)
designed to add more sources later without code changes to the scoring/
analysis layers.

## Discovery method — public indexed search, not scraping

This product does **not** perform direct scraping of Jobinja/Jobvision
(no HTML parsing of their pages, no automated crawling, no bypassing of
access controls). Discovery is designed around:

- **Tavily Search API** (`src/collection/tavily_provider.py`) — the
  **default** live discovery provider. Queries a public search index and
  returns real extracted snippets (unlike a bare citation blob), with
  `include_domains` targeting Jobinja/Jobvision. Requires only a free-tier
  `TAVILY_API_KEY` — **no paid Anthropic/LLM access is required** for
  live discovery or for any other part of the core product.
- **Anthropic Web Search tool** (`src/collection/anthropic_provider.py`)
  — kept as an **optional** alternate live provider
  (`DISCOVERY_PROVIDER=anthropic`), not required.
- **Fixture/mock providers** for offline development — synthetic data
  modeled on real listing shapes (see `docs/data-quality.md`), used for
  100% of automated testing and the default sample pipeline.
- **Future**: official job alerts and permitted public sources; company
  career-page enrichment for jobs the candidate is seriously considering.

Manual searching is explicitly not the primary workflow — the product's
value is in *automating* discovery of relevant postings and turning them
into structured intelligence, not in being a bookmarking tool for
manually-found links.

## Query taxonomy — CORE vs. EXPANDED (search taxonomy, not classification)

All discovery queries live in `data/config/queries.yaml`, not scattered
through code — a Persian + English taxonomy of **38** queries total
(`tier: core` or `tier: expanded`), covering AI/Applied AI, Generative
AI/LLM, Machine Learning, Data Science, Data Analytics, BI, Python/
Automation, Data Engineering adjacency, Marketing/Growth Analytics,
Healthcare/Medical AI, Bioinformatics, and Research.

- **CORE (14 queries)** — the compact, high-value default for any live
  run (`load_core_queries()`). Chosen to maximize distinct career-family
  coverage with minimal redundancy.
- **EXPANDED (38 queries, superset of CORE)** — the full taxonomy
  (`load_expanded_queries()`). **Never runs automatically** — a script
  must explicitly opt in; there is no default code path that widens from
  CORE to EXPANDED on its own.

**Search taxonomy ≠ classification taxonomy.** A query's `career_family`
field in `queries.yaml` is only a loose intent tag for humans reading the
file (and for the mock provider's synthetic titles) — `classify_job_
career_families()` (`src/scoring/families.py`) takes only a job's own
title/snippet/skills as input and has no parameter for "which query found
this job." A job found via a "Python Developer" search can still classify
as `ai_automation` or `generative_ai` from its own content; see
`tests/test_families.py::test_classification_is_evidence_based_not_query_based`.

A small, explicit `first_live_test_query_ids` list (the exact 8 queries:
متخصص هوش مصنوعی، کارشناس هوش مصنوعی، AI Engineer، Data Scientist،
تحلیلگر داده، Data Analyst، کارشناس هوش تجاری، Machine Learning Engineer)
is reserved for the first live validation milestone
(`scripts/test_live_discovery.py`) — deliberately smaller even than CORE.

## Deduplication across search queries

Different queries frequently rediscover the same job. `src/collection/
tavily_provider.py:merge_duplicate_jobs()` collapses same-URL results
found by multiple queries into **one** `DiscoveredJob`, appending every
distinct query text to `discovered_by_queries` rather than counting the
same job two or three times. This happens once per `discover()` call,
inside the provider, before jobs ever reach the rest of the pipeline —
see `tests/test_tavily_provider_parser.py`.

This is separate from the *cross-source* vacancy grouping in
`src/analysis/dedup.py` (the same underlying role posted on both Jobinja
and Jobvision) — see `docs/decisions.md`.

## Provenance

Every `DiscoveredJob` records `source`, `source_job_id` (when available),
`source_url`, `discovery_method`, `discovery_query` (first/primary query),
`discovered_by_queries` (every query that found it), `discovered_at`,
`first_seen_at`/`last_seen_at`, `published_at` (when known), and
`activity_status`. Nothing is presented without a traceable origin.

## Copyright / redistribution posture

- Sample data shipped in this repository is synthetic (see
  `docs/data-quality.md`) — no real job-posting text is stored or
  redistributed.
- Live-mode design stores `source_url` and a short extracted snippet
  (Tavily's `content` field, with `include_raw_content=False` — never a
  full-page mirror) rather than full posting text; any capture goes to
  the gitignored `data/live_captures/`, reviewed by a human before ever
  being copied/minimized into a committed fixture.
- `scripts/test_live_discovery.py` writes its output only to the
  gitignored `data/live_captures/` directory, never directly into
  `data/fixtures/`.

## Cost / credit-aware discovery design

- `MAX_WEB_SEARCH_USES` hard-caps live searches per run, across whichever
  provider is active (default 15 — comfortably covers one full CORE pass;
  EXPANDED mode still never runs automatically regardless of this number).
- `MAX_SEARCH_RESULTS` (default 5) caps results returned per query.
- Tavily calls always use `search_depth="basic"`, never request generated
  answers (`include_answer=False`), and never request full-page extraction
  (`include_raw_content=False`) — see `src/collection/tavily_provider.py`.
- Tavily's free-tier credits are tracked as a search *count*
  (`src/utils/cost_guard.py`), not fabricated as a USD estimate — only the
  optional Anthropic path carries a dollar cost estimate.
- The recommended workflow is **live search once (CORE, or even just the
  8-query first-live-test set) → save a sanitized, reviewed result →
  develop entirely offline against fixtures → live-validate again only
  when something meaningfully changed.**

## Real market sample fixture + pilot enrichment (2026-09-02)

The first live validation succeeded (see PROJECT_STATUS.md — an
environment with network access to `api.tavily.com` resolved the earlier
sandboxed-dev-environment 403 policy denial noted below). A follow-up
session then built the first **tracked, sanitized real-market fixture**:

- `python scripts/test_live_discovery.py` re-run: the same 8-query
  `first_live_test_query_ids` set → 39 unique jobs, 14-15 relevant
  (Discovery Relevance ≥ 40).
- 8 of those 39 jobs were selected as a diversity pilot (AI Specialist/
  Engineer, ML Engineer, Data Scientist, Data Analyst, BI Developer; mixed
  Jobinja/Jobvision) and enriched with **one batched Tavily `extract()`
  call** (`extract_depth="basic"`, 8 URLs in a single request — Tavily
  bills this in credit batches of ~5 URLs, so this pilot cost roughly
  1-2 extract credits, comfortably inside this milestone's "≤10-20
  additional credits" budget) to fetch each posting's full page text.
- That full text was run through the (now Persian/English-vocabulary-
  expanded — see `docs/data-quality.md`) deterministic extractor
  (`src/extraction/pipeline.py:enrich_job`) to derive structured
  `JobSkillRequirement` rows, seniority, work mode, experience/education,
  and domain — **the raw extracted page text itself is never committed**
  (see `data/fixtures/real_market_sample_20260902.json`'s `_comment` and
  CLAUDE.md "No committed real job-posting text"); only the derived
  structured fields plus short (≤220-char) evidence clips are tracked.
- `src/collection/real_sample.py:load_real_sample_jobs()` reassembles this
  into `Job` objects using the SAME `FixtureDiscoveryProvider` +
  `enrich_job()` building blocks as the fixture/mock/live path, and
  `src/pipeline.py:run_real_sample_pipeline()` runs the exact same
  scoring/analysis pipeline as `run_pipeline()` — this is genuinely real
  discovered-sample data, not a parallel demo path, and it costs **$0 /
  zero live calls** on every subsequent run (see `tests/test_real_sample.py`).
- The Streamlit app's sidebar "Data source" toggle
  (`app/common.py:render_mode_banner`) switches between this real sample
  and the fully-synthetic offline fixture, always labeled "real discovered
  sample — NOT a market census" per `docs/data-quality.md`.

## Known limitation: sandboxed dev environment network policy (resolved)

During the Tavily migration, `scripts/test_live_discovery.py` was fully
implemented and validated **offline** first (parser + cross-query-dedup
unit tests against a hand-built fixture —
`data/fixtures/tavily_search_response_sample.json`,
`tests/test_tavily_provider_parser.py`). The very first attempt to run it
live failed with a proxy-level `403` from a dev-sandbox environment whose
egress policy didn't allow outbound HTTPS to `api.tavily.com`; a
subsequent Claude Code on the web session, and this session, both ran from
environments where that host was reachable, and both live calls succeeded
on the first attempt — no code changes were needed to resolve this, only
network egress access.
