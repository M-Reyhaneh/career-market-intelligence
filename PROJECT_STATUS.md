# Project Status Checkpoint

Last updated: Tavily live-discovery migration session.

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

## Unfinished items / what could NOT be completed this session

- **The live Tavily call itself did not complete.** A real `TAVILY_API_KEY`
  was provided and used exactly as instructed (8 queries,
  `search_depth="basic"`, `max_results=5`, domains restricted to
  jobinja.ir/jobvision.ir) — see "Known bug / blocker" below for why.
- Because the live call didn't complete, section 12-14 of the task
  (live-query analysis, unique-job counts, query-efficiency
  KEEP/REMOVE recommendations, a *live*-derived sanitized fixture) could
  **not** be produced with real data. Nothing was fabricated in their
  place — the offline `tavily_search_response_sample.json` fixture
  (synthetic, hand-built) is what backs the parser tests instead.
- Anthropic live validation also still pending (unchanged from before;
  now explicitly deprioritized since Tavily is the default and no
  Anthropic key will be purchased).
- No `.pbix` file (unchanged — documented design only).
- No CI workflow configured (tests run manually via `pytest`).

## Known bugs / blocker

**Not a code bug.** The live Tavily call
(`python scripts/test_live_discovery.py`) failed with:
```
ProxyError(... 'Tunnel connection failed: 403 Forbidden' ...)
```
Diagnosed via this sandbox's own proxy status endpoint
(`curl http://127.0.0.1:46491/__agentproxy/status`), which explicitly
logged:
```
{"kind": "connect_rejected", "detail": "gateway answered 403 to CONNECT
(policy denial or upstream failure)", "host": "api.tavily.com:443"}
```
This dev sandbox's network egress policy does not currently allow
outbound HTTPS to `api.tavily.com` — confirmed a policy denial, not a
credentials, code, or Tavily-account problem (per this environment's own
operating rules, a policy-denied host must be reported, not retried or
routed around — so it was not retried). `pip install tavily-python`
worked fine (`pypi.org`/`files.pythonhosted.org` are allowlisted); the
runtime API host is not.

No other bugs surfaced. All 116 tests pass; the offline pipeline and
Streamlit app are unaffected.

## Git / branch state

- Working branch this session: `claude/trusting-allen-gvygk3`.
- `main` is the GitHub default branch (set by the repo owner between
  sessions) and was kept in sync with `claude/trusting-allen-gvygk3` at
  the end of the prior session; this session's commits will be pushed to
  both to keep them in sync again.

## Exact next task

Complete the first live Tavily validation from an environment whose
network policy allows `api.tavily.com` (e.g. your own machine, or a
Claude Code on the web environment configured with broader network
access than this dev sandbox's default) — the code needs no further
changes for this, only network egress.

## Exact command(s) to run next

```bash
# From an environment that can reach api.tavily.com:
cd career-market-intelligence
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
echo 'TAVILY_API_KEY=tvly-...' >> .env   # your real key

# Confirm nothing regressed first:
python -m pytest -q

# Run the exact 8-query first-live-test milestone:
python scripts/test_live_discovery.py
```

After that succeeds, per the task's own stop condition: **do not**
automatically run EXPANDED mode or dozens of additional queries. Review
the printed per-query efficiency analysis, decide on any CORE query
adjustments, optionally promote a sanitized/minimized version of the
saved `data/live_captures/tavily_live_discovery_*.json` into
`data/fixtures/` by hand, and report back before further live calls.
