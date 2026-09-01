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

- **Anthropic Web Search tool** (`src/collection/anthropic_provider.py`) —
  queries a public search index and returns indexed results (title, URL,
  page age) with a `web_search` tool that respects `allowed_domains`
  targeting. This is the intended live discovery path.
- **Fixture/mock providers** for offline development — synthetic data
  modeled on real listing shapes (see `docs/data-quality.md`), used for
  100% of the work in this repository so far.
- **Future**: official job alerts and permitted public sources; company
  career-page enrichment for jobs the candidate is seriously considering.

Manual searching is explicitly not the primary workflow — the product's
value is in *automating* discovery of relevant postings and turning them
into structured intelligence, not in being a bookmarking tool for
manually-found links.

## Query taxonomy

All discovery queries live in `data/config/queries.yaml`, not scattered
through code, with a Persian + English taxonomy per career family
(`data_scientist_en` / `data_scientist_fa`, etc.). A small, explicit
`first_live_test_query_ids` subset (3 queries: Data Scientist, AI
Engineer/Specialist, Data Analyst) is reserved for the first live
validation milestone (`scripts/test_live_discovery.py`) to keep the
first real API spend minimal.

## Provenance

Every `DiscoveredJob` records `source`, `source_job_id` (when available),
`source_url`, `discovery_method`, `discovery_query`, `discovered_at`,
`first_seen_at`/`last_seen_at`, `published_at` (when known), and
`activity_status`. Nothing is presented without a traceable origin.

## Copyright / redistribution posture

- Sample data shipped in this repository is synthetic (see
  `docs/data-quality.md`) — no real job-posting text is stored or
  redistributed.
- The intended live-mode design stores a `source_url` and minimal
  metadata rather than mirroring full posting text; any full-text
  enrichment captured live (`data/live_captures/`, gitignored) is meant
  for the candidate's own personal use, reviewed by a human before ever
  being copied into a committed fixture, and minimized/redacted at that
  point.
- `scripts/test_live_discovery.py` writes its output only to the
  gitignored `data/live_captures/` directory, never directly into
  `data/fixtures/`.

## Cost-aware discovery design

- `MAX_WEB_SEARCH_USES` hard-caps searches per run.
- `PROJECT_API_BUDGET_USD` (~$3 total) is enforced by
  `src/utils/cost_guard.py`, which raises before a call that would exceed
  budget rather than after.
- The recommended workflow is **live search once → save a sanitized,
  reviewed result → develop entirely offline against fixtures → live
  validate again only when something meaningfully changed.**
