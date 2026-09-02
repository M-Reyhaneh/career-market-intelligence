# Project Status Checkpoint

Last updated: First live Tavily discovery validation session (completes the
milestone the prior session was blocked on by network policy).

## What has been completed

**Base product** (prior session, offline portfolio-grade version): full
discovery → normalization → dedup → relevance → extraction → fit → skill
gap → skill unlock → career snapshot → project recommendations →
persistence pipeline, Streamlit app, docs, tests. See git history for
details.

**This session — Tavily migration** (per user request: no Anthropic API
key will be purchased; Tavily key provided):

- `TAVILY_API_KEY` set as the default live discovery credential.
  `DISCOVERY_PROVIDER=tavily` is now the default when `DISCOVERY_MODE=
  live`; `DISCOVERY_PROVIDER=anthropic` remains available but optional
  and not required for anything in the core product.
- `src/collection/tavily_provider.py` — `TavilyDiscoveryProvider` +
  `parse_tavily_response()` (pure parser) + `build_tavily_search_params()`
  + `merge_duplicate_jobs()` (cross-query dedup, same URL found by
  multiple queries collapses to one `DiscoveredJob` with merged
  `discovered_by_queries` provenance).
- `DiscoveredJob.discovered_by_queries: list[str]` added to the model
  (additive, default `[]`, does not break existing fixtures/tests).
- `data/config/queries.yaml` rewritten: 38 queries total (Persian +
  English) covering AI/Applied AI, GenAI/LLM, ML, Data Science, Data
  Analytics, BI, Python/Automation, Data Engineering adjacency,
  Marketing/Growth, Healthcare AI, Bioinformatics, Research. Split into
  `tier: core` (14, the live default) and the full `expanded` set (38,
  never runs automatically). `first_live_test_query_ids` updated to the
  exact 8 queries specified for the first live milestone.
- `src/collection/factory.py` — selects Tavily vs. Anthropic for
  `DISCOVERY_MODE=live`; falls back cleanly to `FixtureDiscoveryProvider`
  (with a printed notice, not a crash) if the selected provider's API key
  is missing.
- `src/pipeline.py` — live runs default to the CORE query set; fixture/
  mock runs keep requesting the full taxonomy (harmless — fixture
  matching is by query id against the fixture file, so this does not
  change the offline sample pipeline's output at all).
- `src/utils/cost_guard.py` — `record_web_search(provider=...)` now
  reports search *count* for Tavily without fabricating a USD estimate
  (only the Anthropic path carries a dollar figure); default
  `MAX_WEB_SEARCH_USES` raised 3 → 15 (covers one full CORE pass).
- `src/config/settings.py` — added `discovery_provider`, `tavily_api_key`,
  `max_search_results`, `tavily_search_depth`, `has_tavily_key`; extended
  `safe_repr()` to report Tavily key SET/NOT SET without ever printing it.
- `scripts/test_live_discovery.py` — rewritten: Tavily-first, runs the
  exact 8 queries, prints per-query stats (raw/jobinja/jobvision counts,
  titles, URLs, relevance, completeness), aggregate stats (total queries,
  raw results, unique jobs, duplicates removed, relevant jobs), and a
  query-efficiency KEEP/MAYBE-REMOVE recommendation per query. Falls back
  to the Anthropic path if `DISCOVERY_PROVIDER=anthropic`. Exits cleanly
  (code 0) with clear instructions if no relevant key is set.
- Offline test fixture + tests written and passing **before** any live
  call: `data/fixtures/tavily_search_response_sample.json`,
  `tests/test_tavily_provider_parser.py` (10 tests: parsing, unknown-
  domain handling, missing title/url skip, deterministic stable ids,
  cross-query dedup at the provider level, budget-guard integration, key-
  missing error).
- `tests/test_families.py` — added tests explicitly locking in that
  career-family classification is evidence-based (title/snippet/skills)
  and structurally cannot use "which query found this job" — the
  classifier function has no such parameter.
- Docs updated: `README.md`, `docs/data-sources.md` (new CORE/EXPANDED +
  cross-query-dedup + known-limitation sections), `docs/decisions.md`
  (3 new decision entries), `docs/architecture.md`, `CLAUDE.md`,
  `.env.example`, `requirements.txt` (+`tavily-python`).

## What is currently working

- `python scripts/run_sample_pipeline.py` — unaffected by the migration:
  same 32 jobs discovered, same 11 with Current Fit, same top matches.
  $0 cost, exits 0.
- `streamlit run app/streamlit_app.py` — all 9 pages still render with no
  errors (re-verified via headless run + Playwright after the migration).
- `python scripts/test_live_discovery.py` with no key set — exits cleanly
  (code 0) with Tavily-specific setup instructions.
- **Tavily parser + cross-query dedup — fully validated offline** (10
  passing tests against a hand-built fixture).

## Tests that pass

```
python -m pytest -q
```
**116 passed** (as of last run this session; was 104 before this
session's 12 new tests). Covers everything from the base product plus:
Tavily response parsing, Tavily search-param building (never requests
generated answers or raw content, `search_depth="basic"`, configurable
`max_results`), provider-level cross-query deduplication, budget-guard
integration for Tavily, and evidence-based (not query-based) career-family
classification.

## This session — first live Tavily validation (COMPLETE)

Ran from a Claude Code on the web environment whose network policy allows
`api.tavily.com` (the prior dev-sandbox session was blocked by a 403 policy
denial on that host — see git history for that session's notes). No code
changes were needed; this session only executed the already-implemented
milestone:

- Connectivity to `api.tavily.com` confirmed (HTTP 200) before spending any
  credits; the key was loaded from the environment into a gitignored
  `.env` and never printed (`Settings.safe_repr()` reported
  `tavily_api_key=SET` only).
- `python -m pytest -q` run **before** the live call: 116/116 passed
  (baseline confirmed clean).
- `python scripts/test_live_discovery.py` run exactly once, exactly as
  specified: the 8 queries in `first_live_test_query_ids`
  (`ai_specialist_fa, ai_kardan_fa, ai_engineer_en, data_scientist_en,
  data_analyst_fa, data_analyst_en, bi_analyst_fa, ml_engineer_en`),
  `search_depth="basic"`, `max_results=5`, `jobinja.ir`/`jobvision.ir`
  only, no generated answers, no raw content extraction, no EXPANDED
  queries, no retries.
- **Result: total_raw_results=40, unique_jobs=39, duplicates_removed=1,
  relevant jobs (Discovery Relevance ≥ 40) = 15.** Source split (unique):
  jobinja=25, jobvision=14. Completeness split (unique): discovery_only=33,
  partially_enriched=6 (no fully_enriched — this script deliberately does
  not run LLM extraction). Tavily searches consumed: 8 (1 per query, as
  budgeted; `guard.web_searches_used == 8`); no USD cost estimate for
  Tavily (free-tier credits, not a project-budget dollar figure — by
  design per `src/utils/cost_guard.py`).
- **Query efficiency analysis: all 8 queries → KEEP.** Every query
  contributed at least 4 unique results with no MAYBE-REMOVE flags.
  `Machine Learning Engineer` was the standout (5/5 unique, 0 overlap,
  avg relevance 62.0 — the highest of all 8). Only 1 cross-query
  duplicate across all 40 raw results, meaning the 8 queries are already
  well-diversified rather than redundant with each other.
  Observed noise pattern (not a CORE-set change, just a note for future
  query tuning): a handful of low-relevance hits (score ~22) are Jobinja/
  Jobvision *category or filtered-listing pages* (e.g. "فرصت‌های شغلی با
  مهارت هوش مصنوعی") rather than individual job postings — expected given
  `search_depth="basic"` with no page-content extraction to disambiguate.
  **Recommendation: keep the current 8-query subset in CORE unchanged**;
  no query should be dropped or rotated out based on this single run.
- Sanitized live capture saved to
  `data/live_captures/tavily_live_discovery_20260902T084816Z.json`
  (gitignored, not committed — per `CLAUDE.md`, live captures require
  human review/minimization before ever being promoted into
  `data/fixtures/`; that promotion was intentionally **not** done
  automatically this session).
- `python -m pytest -q` re-run **after** the live call: 116/116 still
  passed — zero regressions from exercising the live path.

## Unfinished items / what could NOT be completed this session

- The saved live capture has not been hand-reviewed/minimized/promoted
  into `data/fixtures/` — that step is explicitly human-gated by
  `CLAUDE.md` ("No committed real job-posting text... reviewed and
  minimized by a human before ever being promoted into
  `data/fixtures/`") and was intentionally left for the repo owner.
- No CORE query-set edits were made — this run's own efficiency analysis
  recommended keeping all 8 tested queries as-is; the remaining 6
  CORE-tier queries (outside `first_live_test_query_ids`) were not
  exercised live this session (out of scope per the task).
- Anthropic live validation still pending (unchanged from before;
  deprioritized — Tavily is the default and no Anthropic key is
  purchased).
- No `.pbix` file (unchanged — documented design only).
- No CI workflow configured (tests run manually via `pytest`).

## Known bugs / blocker

None. The prior session's blocker (`api.tavily.com` denied by dev-sandbox
egress policy) does not apply to this environment — connectivity was
confirmed and the live call succeeded on the first attempt.

## Git / branch state

- Working branch this session: `claude/tavily-live-discovery-7xfqdk`,
  branched from `main` (which already contained the full Tavily
  integration from the prior session, unchanged by this session — no
  redesign or reimplementation was done).
- Per this session's instructions, changes are committed and pushed only
  to `claude/tavily-live-discovery-7xfqdk`, left ready for a pull request
  into `main`. This branch was not merged or pushed to `main` directly.

## Exact next task

1. Repo owner reviews `data/live_captures/tavily_live_discovery_*.json`
   (gitignored, local to whatever environment ran the live test) and, if
   comfortable with the content, hand-minimizes a sanitized subset into
   `data/fixtures/` to strengthen the parser test fixtures with real
   response shapes.
2. Open a PR from `claude/tavily-live-discovery-7xfqdk` into `main`.
3. Optionally repeat this same 8-query live validation periodically (not
   automatically) to sanity-check the CORE query set stays productive as
   Jobinja/Jobvision listings change.
