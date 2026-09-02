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

## Real market sample fixture — real, but still a sample

`data/fixtures/real_market_sample_20260902.json` is different: it's a
sanitized, minimized derivative of one **real** live Tavily discovery pass
plus a small real Tavily `extract()` enrichment pass (see
`docs/data-sources.md`). Unlike the synthetic fixtures above, its 39 job
rows are genuinely-discovered Jobinja/Jobvision postings — but the same
"sample, not census" rule from above applies with extra force here: this
is one 8-query pass captured on one day, not a representative or complete
picture of either platform. The Streamlit app labels this view "Real
discovered sample — NOT a market census" wherever it's shown, and all
figures are phrased as "within the current real discovered sample."

Two completeness populations exist in this one fixture:

- **8 pilot-enriched jobs** (`full_requirements_available`/
  `substantially_enriched`, real structured requirements from a real
  Tavily `extract()` page fetch) — these get real Current Fit, Achievable
  Fit, and count toward Skill Gap.
- **31 discovery-only/partially-enriched jobs** (title + Tavily search
  snippet only) — same as any other discovery-only job, these correctly
  get **no** Current Fit score (see the completeness-tiers table above).

No raw extracted page text is committed for the pilot jobs — only derived
structured fields and short evidence clips (≤220 chars each); see
CLAUDE.md "No committed real job-posting text" and `tests/test_real_sample.py`.

## Required vs. preferred phrase vocabulary (Persian + English)

`src/extraction/deterministic.py` recognizes requirement strength two
ways, both evidence-based and both capped by the same "never invent a
`required_level`" rule:

- **Section headers** (`_SECTION_MARKERS`) — beyond the original bare
  `Required:`/`نیازمندی‌های الزامی:`, also `Required Qualifications`,
  `Required Skills`, bare `Requirements`, `key Requirements`,
  `Preferred/Optional Skills`, `Nice to Have(s)`, `مهارت‌های الزامی`,
  `مهارت‌های مورد نیاز`, `توانمندی‌های تخصصی`, `مهارت‌های امتیازی`,
  `امتیاز محسوب می‌شود` — matched whether the label is followed by a colon
  (`Required: Python`) or sits on its own line (`Required Skills\nPython`).
  A set of neutral **boundary** markers (`Job Description`, `About the
  Role`, `درباره شرکت`, `شرح موقعیت شغلی`, …) close a section without
  themselves being a category, so a "key Requirements" block near the top
  of a real full-page extraction can't silently swallow unrelated
  marketing prose further down the page before the real bullet list.
- **Line-level cues** (`_REQUIRED_CUES` / `_PREFERRED_CUES`) — checked per
  line/sentence, and these win over the enclosing section's default when
  they disagree: `الزامی`, `ضروری`, `تسلط به`, `تسلط کامل`, `آشنایی کامل`,
  `must have`/`mandatory` read as required; `ترجیحاً`, `آشنایی با`,
  `مزیت محسوب می‌شود`, `امتیاز محسوب می‌شود`, `nice to have`/`plus`/
  `advantage`/`bonus` read as preferred. This also runs as a free-floating
  pass over the whole text (lower confidence), so a posting with no clean
  headers at all still yields real evidence-based rows instead of nothing.
  Recognizing that Persian requirement-strength phrasing is heuristic, not
  a perfect grammar — a mis-phrased or unusually-worded bullet can still
  be missed or misclassified.
