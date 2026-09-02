# Project Status Checkpoint

Last updated: Real Job Enrichment + Real Candidate Fit Pilot session.

## What has been completed

**Base product** (earlier sessions, offline portfolio-grade version): full
discovery → normalization → dedup → relevance → extraction → fit → skill
gap → skill unlock → career snapshot → project recommendations →
persistence pipeline, Streamlit app, docs, tests.

**Tavily migration + first live validation** (earlier sessions): Tavily is
the default live discovery provider, no paid Anthropic key required; first
live 8-query CORE validation succeeded (40 raw results, 39 unique jobs, 15
relevant). See git history for details.

**This session — Real Job Enrichment + Real Candidate Fit Pilot:**

1. **Confirmed clean starting state.** Branch already contained the merged
   Tavily-migration work; `python -m pytest -q` → 116/116 passing before
   any change; working tree clean.
2. **No sanitized real fixture existed yet** in the repo (`data/live_captures/`
   is gitignored and empty in a fresh session, as expected). Re-ran the
   already-validated 8-query CORE live Tavily test
   (`python scripts/test_live_discovery.py`) — **8 Tavily searches**,
   40 raw results, 39 unique jobs, 15 relevant (Discovery Relevance ≥ 40),
   jobinja=25/jobvision=14 (unique split). Matches the prior milestone's
   numbers almost exactly.
3. **Selected an 8-job enrichment pilot** (within the 6-10 job scope),
   favoring diversity: AI Specialist (NLP, PART AI Research Center,
   Jobinja), AI Engineer — Speech & Audio ML (ZharfaTech, Jobvision), 2×
   Machine Learning Engineer (RoomVu/Jobinja, AI Techlife/Jobvision), 2×
   Data Scientist (Snapp/Jobinja, Azki/Jobvision), Data Analyst
   (Neshatrokh, Jobinja), BI Developer (Tart, Jobinja).
4. **Enrichment**: one batched Tavily `extract()` call (`extract_depth=
   "basic"`, all 8 pilot URLs in a single request — Tavily bills this in
   ~5-URL credit batches, so an estimated 1-2 extract credits total, well
   inside the "≤10-20 additional credits" budget for this milestone; no
   further live calls were made after that single batch). This is a
   compliant Tavily API fetch, not scraping or anti-bot circumvention.
5. **Deterministic extraction upgraded** (`src/extraction/deterministic.py`)
   against real full-page text shapes observed in the pilot response:
   - Section headers broadened beyond the original bare `Required:`/
     `نیازمندی‌های الزامی:` — `Required Qualifications`, `Required Skills`,
     bare `Requirements`, `key Requirements`, `Preferred/Optional Skills`,
     `Nice to Have(s)`, `مهارت‌های الزامی`, `مهارت‌های مورد نیاز`,
     `توانمندی‌های تخصصی`, `مهارت‌های امتیازی`, `امتیاز محسوب می‌شود` —
     matched whether followed by a colon or sitting on its own line.
   - **Neutral boundary markers** (`Job Description`, `About the Role`,
     `درباره شرکت`, `شرح موقعیت شغلی`, …) stop a section from silently
     swallowing marketing/company-blurb prose between a top-of-page
     summary header and the real bullet list further down — a real,
     observed failure mode before this fix (AI Techlife's posting leaked
     "Computer Vision"/"time series" from a company tagline into
     "required skills" until this was added).
   - **Line-level requirement-strength cues**, Persian + English, checked
     per line and overriding the enclosing section's default when they
     disagree: `الزامی`/`ضروری`/`تسلط به`/`تسلط کامل`/`آشنایی کامل`/
     `must have`/`mandatory` → required; `ترجیحاً`/`آشنایی با`/`مزیت
     محسوب می‌شود`/`امتیاز محسوب می‌شود`/`nice to have`/`plus`/`advantage`/
     `bonus` → preferred. Also runs as a free-floating pass so postings
     with no clean headers at all still yield evidence-based rows.
   - **Experience extraction**: Persian word-number ranges ("سه تا شش
     سال" → 3.0, taking the lower/minimum bound) within a recognized
     experience section only; "کمتر از X سال" (an upper bound) is
     correctly left unset rather than invented as a minimum; a sanity
     ceiling (<20 years) rejects a real observed extraction artifact where
     a source page's "2-4 years" collapsed into literal "24 years" after
     its en-dash didn't survive text extraction.
   - `extract_education_requirement` now returns only the first line of
     its matched segment (a real Jobinja structured field otherwise ran on
     into unrelated "این آگهی منقضی شده است..." footer boilerplate).
   - 10 new/expanded tests in `tests/test_extraction_deterministic.py`
     (20 total, up from 10) covering all of the above with synthetic text
     modeled on the real shapes — never real posting text in the repo.
6. **Sanitized, tracked real fixture**:
   `data/fixtures/real_market_sample_20260902.json` — all 39 discovered
   jobs (title/company/source/URL/query provenance/discovered_at/
   Tavily-score/relevance-at-capture/completeness-at-capture, snippets
   truncated to ≤400 chars) plus a `pilot_enrichment` block for the 8
   pilot jobs holding only **derived structured fields** (skills,
   requirement type, required/preferred, ≤220-char evidence clips,
   seniority, work mode, experience years, education, domain,
   responsibilities summary ≤200 chars) — **no raw extracted page text is
   committed anywhere**, per CLAUDE.md "No committed real job-posting
   text." The full raw extract() response stayed in the gitignored
   `data/live_captures/` only.
7. **`src/collection/real_sample.py`** (`load_real_sample_jobs()`) reuses
   `FixtureDiscoveryProvider` + `enrich_job()` — the exact same building
   blocks as fixture/mock/live discovery — to reconstruct `Job` objects
   from the tracked fixture, merging in the pilot's stored structured
   enrichment where present.
8. **`src/pipeline.py`**: refactored into `_assemble_pipeline_result()`
   (everything downstream of "we have a `Job` list") shared by the
   existing `run_pipeline()` and the new `run_real_sample_pipeline()` —
   real-sample jobs run through the **identical** relevance/fit/achievable-
   fit/skill-gap/apply-classification/project-recommendation logic as the
   synthetic sample, never a parallel scoring path. $0 cost, zero live
   calls, every run.
9. **Streamlit app**: sidebar "Data source" toggle (Sample/synthetic vs.
   Real market sample) on every page (`app/common.py:render_mode_banner`),
   clearly labeled "Real discovered sample — NOT a market census." Held in
   a process-wide `st.cache_resource` singleton rather than
   `st.session_state`, because Streamlit's folder-based multipage
   navigation does a full browser navigation per sidebar click (confirmed
   via headless Playwright testing — `st.session_state` and even
   `st.query_params` both reset on that navigation); a plain module-level
   cached dict survives it. Verified with a real headless Playwright
   session driving `streamlit run app/streamlit_app.py`: toggled to real
   mode on the home page, navigated to My Best Matches / Job Detail /
   Skill Gap / Project Recommendations / Data Quality About via sidebar
   clicks — real-mode banner and real data stayed correctly selected on
   every page, zero rendering errors; toggling back to Sample also
   persisted correctly.
10. **Tests**: 22 new tests total (138 passing, up from 116) —
    `tests/test_extraction_deterministic.py` (+10), new
    `tests/test_real_sample.py` (9: fixture loading, pilot vs. non-pilot
    completeness gating, no-full-text-committed, no-invented-required-
    level, $0/zero-live-call pipeline, fit-gating, shared-scoring-path,
    sample-not-census framing), new `tests/test_app_common.py` (3: the
    Sample/Real dispatch logic and the shared-singleton mechanism the
    cross-page persistence depends on).

## What is currently working

- `python scripts/run_sample_pipeline.py` — unaffected: same 32 jobs, same
  11 with Current Fit, $0 cost.
- `streamlit run app/streamlit_app.py` — all 9 pages render with no errors
  in both Sample and Real market sample modes (re-verified this session).
- `python -m pytest -q` — **138 passed**, 0 failed.
- Real market sample: **39 real discovered jobs, 8 real-enriched with
  Current Fit / Achievable Fit / Skill Gap contribution**, $0 cost on
  every subsequent run (no live calls needed again).

## Real pilot results (this session)

**Fit results** (career family / Current Fit / Achievable Fit / confidence
/ main gaps / recommendation):

| Job (company) | Career family | Current Fit | Achievable Fit | Confidence | Main gaps | Recommendation |
|---|---|---|---|---|---|---|
| AI Specialist – NLP (PART AI Research Center) | AI Engineering | 67.3 | 73-82 | medium | nlp | Apply + build concurrently |
| AI Engineer – Speech & Audio ML (ZharfaTech) | AI Engineering | 83.5 | 85-88 | medium | none | Apply now |
| Data Scientist (Snapp) | Data Science | 65.0 | 69-77 | medium | none | Apply + build concurrently |
| Senior Data Scientist (Azki) | Data Science | 65.5 | 70-79 | medium | mysql, kubernetes, airflow | Apply + build concurrently |
| Data Analyst (Neshatrokh) | Data / Analytics | 74.5 | 74-74 | medium | none | Apply now |
| BI Developer (Tart) | Data / Analytics | 40.8 | 46-56 | medium | dimensional_modeling, etl, dax | Build quick proof first |
| Machine Learning Engineer, remote (RoomVu) | Machine Learning | 69.7 | 72-78 | medium | nlp | Apply + build concurrently |
| Machine Learning Engineer (AI Techlife) | Machine Learning | 59.2 | 64-74 | medium | mysql, kubernetes, etl | Apply + build concurrently |

**Top recurring skill gaps** (required-in-jobs / preferred-in-jobs, across
this 8-job real pilot): `nlp` (2/1), `etl` (2/0), `kubernetes` (2/0),
`mysql` (2/0), `airflow` (1/1), `dax` (1/0), `dimensional_modeling` (1/0),
`english_communication` (1/0).

**Portfolio project recommendations** (from real recurring gaps, never one
project per job):
- **MLOps Model Deployment Pipeline** (CI/CD + containerized serving,
  flagship) — targets the `kubernetes`/`mlops`-shaped gap recurring across
  4 jobs in AI Engineering / Machine Learning.
- **Analytics Engineering Pipeline** (Airflow + PostgreSQL + dbt-style
  modeling, flagship) — targets the `etl`/`airflow`/`postgresql`-shaped
  gap recurring across 4 jobs in Data Analytics / data-engineering-
  adjacent roles.
- **Power BI Star-Schema Sales/Ops Dashboard** (micro project) — targets
  the `dax`/`dimensional_modeling` gap seen in the BI Developer role.

## Unfinished items / known limitations

- The real fixture is a **single day's, single 8-query capture** — not
  refreshed periodically, not a market census (repeatedly emphasized in
  the UI and docs per CLAUDE.md).
- Only 8 of the 39 discovered jobs are enriched; the other 31 remain
  discovery-only/partially-enriched by design (no snippet-based fit
  fabrication).
- Persian requirement-strength phrase detection is heuristic, not a
  grammar — an unusually-phrased bullet can still be missed or
  misclassified (documented in `docs/data-quality.md`).
- `responsibilities_summary` extraction still misses Persian headers with
  no colon and no recognized keyword variant (e.g. "وظایف اصلی" without a
  colon) — cosmetic only, not used in any score.
- No `.pbix` file (unchanged — documented design only). No CI workflow
  configured (tests run manually via `pytest`).
- Anthropic live validation still not attempted (unchanged — deprioritized,
  Tavily remains the default and no Anthropic key is purchased).

## Known bugs / blocker

None.

## Cost / credit usage this session

- **Discovery**: 8 Tavily search calls (the validated CORE 8-query test),
  same as the prior milestone — no new discovery queries were run.
- **Enrichment**: 1 Tavily `extract()` call, batched across all 8 pilot
  URLs in a single request (`extract_depth="basic"`) — Tavily's
  documented credit model bills `extract` in ~5-URL batches, so this is
  an estimated 1-2 credits total; no per-job separate calls were made.
- **No paid Anthropic API used.**
- Total this session: **8 discovery searches + 1 batched extract call** —
  well inside the "≤10-20 additional credits" ceiling this milestone set
  for enrichment.

## Git / branch state

- Working branch this session: `claude/optimistic-wozniak-pbbp50`.
- Per this session's instructions, changes are committed and pushed only
  to this branch, left ready for a pull request into `main`. Not merged or
  pushed to `main` directly.

## Exact next task

1. Open a PR from `claude/optimistic-wozniak-pbbp50` into `main`.
2. Optionally repeat the 8-query live validation + pilot enrichment
   periodically (not automatically) to keep the tracked real-market
   fixture reasonably current as Jobinja/Jobvision listings change.
3. Consider widening the pilot enrichment pool (still within the small,
   deliberate-opt-in budget this project's cost-guard design calls for)
   once there's a concrete reason to.
