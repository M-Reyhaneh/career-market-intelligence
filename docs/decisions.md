# Architecture decisions

Each entry: the decision, why, and the alternative considered.

## Deterministic scoring, LLM-optional

**Decision:** Discovery Relevance, Current Job Fit, Skill Gap, Skill
Unlock, Near-Term Achievable Fit, Career Path Snapshot, and Apply-Now/
Build-First are all pure functions over structured data with configurable
weights. No score asks an LLM "rate this 0-100."

**Why:** (1) Explainability — every number needs a component breakdown a
candidate can actually act on, not a black box. (2) Cost — the project has
a ~$3 total budget; a scoring model that calls an LLM per job would blow
through that on a handful of jobs. (3) Testability — deterministic scoring
is unit-testable without mocking an API.

**Alternative considered:** LLM-as-judge scoring with a rubric prompt.
Rejected as the primary mechanism for the reasons above; kept as an
*optional structured extraction* step only (turning free text into the
same typed fields deterministic extraction produces), never as a scorer.

## Snippets are never treated as full requirements

**Decision:** `DataCompleteness` is an explicit, code-enforced tier
(`discovery_only` → `partially_enriched` → `substantially_enriched` →
`full_requirements_available`). `compute_job_fit()` refuses to return a
score for `discovery_only` jobs, and separately refuses to score any job
whose `requirements` list is empty, regardless of its completeness label.

**Why:** A search-result snippet mentioning "Python, SQL, ML" is not the
same as a posting's actual Required/Preferred sections. Scoring off a
snippet would produce a confident-looking number built on almost no
information — exactly the failure mode the product spec calls out
explicitly (§11, §45).

**Alternative considered:** Score everything with a low-confidence flag.
Rejected: a visible number, even flagged "low confidence," still gets
read as a number. Returning `None` and showing Relevance instead is a
stronger guarantee.

## Discovery Relevance vs. Current Job Fit vs. Near-Term Achievable Fit

**Decision:** Three separate models, never collapsed into one score.

**Why:** They answer different questions with different reliability. A
job can be highly *relevant* (worth reading) with zero *fit* data yet
available. A job can have low *current* fit but strong *achievable* fit
within a 1-3 month horizon (the candidate's actual value proposition, per
the product brief). Merging these into one number would hide exactly the
distinction the product exists to surface — "what's realistic now vs.
soon."

## Career-family classification is many-to-many

**Decision:** `job_career_families` (join table via `JobCareerFamily`
models), not a single `family` column on `Job`.

**Why:** A posting titled "AI Engineer — Computer Vision, Healthcare" is
legitimately both AI Engineering and Healthcare AI. Forcing one label
loses real information the Career Path Snapshot and Skill Gap pages
depend on.

## Vacancy grouping over deletion

**Decision:** Cross-source duplicate detection produces `vacancy_groups` +
`job_vacancy_memberships` with a `match_confidence`, never a silent
merge/delete.

**Why:** Cross-source matching (normalized company + title, optionally
fuzzy) is a heuristic, not ground truth. Deleting a "duplicate" that
turns out to be a different role would destroy real data; keeping every
job with a reviewable confidence-scored grouping is reversible and honest
about uncertainty.

## SQLite for development, PostgreSQL as the target schema

**Decision:** `sql/schema.sql` is the PostgreSQL-target design; a
mirrored SQLite schema (`src/persistence/sqlite_schema.py`) backs local
dev and the sample pipeline.

**Why:** Requiring a running Postgres instance would contradict the "must
run without external setup" completion criteria. SQLite 3.25+ supports
the same window-function syntax, so the analytical SQL work is real, not
simulated — see `docs/architecture.md`.

## Tavily as the default live discovery provider

**Decision:** `DISCOVERY_PROVIDER=tavily` is the default when
`DISCOVERY_MODE=live`; the Anthropic Web Search provider remains
implemented but becomes strictly optional (`DISCOVERY_PROVIDER=anthropic`).

**Why:** The project owner decided not to purchase Anthropic API access.
Tavily offers a purpose-built search API with a free-credit tier, real
extracted snippets (rather than an opaque citation blob), and no
dependency on an LLM provider at all — a better fit for "the core product
must not require a paid LLM" than continuing to gate live discovery behind
Anthropic. The existing `DiscoveryProvider` adapter interface (see below)
made this a pure addition, not a rewrite: `TavilyDiscoveryProvider`
implements the same `discover()` contract, and `src/collection/factory.py`
is the only place that had to learn a new provider name.

**Alternative considered:** Drop the Anthropic provider entirely. Rejected
— it is a working, tested, documented adapter that costs nothing to keep
available for a user who *does* have Anthropic access and wants to compare
providers; "optional" is a stronger guarantee than "deleted."

## CORE vs. EXPANDED query taxonomy

**Decision:** The 38-query taxonomy is split into a `tier: core` subset
(14 queries) and the full `expanded` set (38, superset of core).
`load_core_queries()` is what any live run uses by default;
`load_expanded_queries()` exists but nothing calls it automatically.

**Why:** The product spec calls for comprehensive Persian+English
vocabulary coverage (AI, GenAI, ML, Data Science/Analytics, BI, Python/
Automation, Data Engineering, Marketing, Healthcare AI, Bioinformatics,
Research) without turning "vocabulary coverage" into "run 38 live searches
by default." Splitting the concern — documented, complete vocabulary vs. a
deliberately curated cost-efficient default — lets both goals be true at
once. CORE selection favors one query per major role variant most likely
to surface distinct results, based on which terms are actually distinct
enough to be worth a separate search versus safely combined with "OR"
into a broader query.

## Cross-query deduplication lives inside the discovery provider

**Decision:** `TavilyDiscoveryProvider.discover()` (via the pure
`merge_duplicate_jobs()` function) deduplicates same-URL results across
the queries in a single `discover()` call, before returning
`DiscoveredJob`s to the rest of the pipeline.

**Why:** The same job routinely surfaces from multiple search terms (e.g.
"AI Engineer" and "متخصص هوش مصنوعی" both finding the same posting). This
is a different concern from the *cross-source* vacancy grouping in
`src/analysis/dedup.py` (same role posted on two different sites, kept as
reviewable groups with a confidence score) — cross-query dedup is a single
provider's own bookkeeping about a single discovery pass and has no
ambiguity to preserve: it's unambiguously the same URL, so it collapses to
one job outright, merging `discovered_by_queries` provenance rather than
picking one query's result and discarding the others' evidence.

## Provider adapter pattern for discovery

**Decision:** One `DiscoveryProvider` interface, three implementations,
selected by `DISCOVERY_MODE`.

**Why:** The Anthropic API key was not available during development. The
adapter pattern means the live provider (`AnthropicWebSearchDiscoveryProvider`)
could be fully implemented, documented as unvalidated, and unit-tested via
a hand-built fixture resembling Anthropic's documented response shape —
without blocking any other part of the product on API access.

## Cost estimates in `src/utils/cost_guard.py` are planning approximations

**Decision:** `ESTIMATED_WEB_SEARCH_COST_PER_USE` and per-token cost
constants are conservative planning numbers, explicitly commented as such,
not pulled live from Anthropic's pricing API.

**Why:** No live account access to confirm exact current pricing at
build time. The guard's job is to stop spend *before* it happens — a
slightly conservative estimate is the safe failure direction. Getting the
exact number right changes what the guard *reports*, not whether it stops
runaway spend against the ~$3 budget. It should be revisited against
Anthropic's published pricing before real spend.
