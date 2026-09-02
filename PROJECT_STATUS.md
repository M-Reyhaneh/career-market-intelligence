# Project Status Checkpoint

Last updated: end of initial build session (offline portfolio-grade version).

## What has been completed

Full offline-mode product, per the original spec:

- Config-driven taxonomies (`data/config/*.yaml`): skills, career families,
  discovery queries, scoring weights, project templates.
- Typed domain models (`src/models/`).
- Persian/English text normalization + skill-alias matching (`src/normalization/`).
- Discovery provider interface with fixture / mock / live (Anthropic Web
  Search) implementations (`src/collection/`).
- Deterministic requirement extraction + optional budget-guarded LLM
  extraction (`src/extraction/`).
- Discovery Relevance Score, data-completeness gating, career-family
  classification, Current Job Fit (`src/scoring/`).
- Skill Gap, Skill Unlock simulation, Near-Term Achievable Fit, Career
  Path Snapshot, cross-source dedup (`src/analysis/`).
- Apply-Now/Build-First classifier + Portfolio Gap Solver (`src/recommendations/`).
- SQLite dev persistence mirroring a PostgreSQL-target schema, with real
  JOIN/CTE/window-function SQL (`src/persistence/`, `sql/`).
- End-to-end pipeline orchestration (`src/pipeline.py`) + CLI scripts
  (`scripts/run_sample_pipeline.py`, `scripts/test_live_discovery.py`).
- 9-page Streamlit app (`app/`).
- ~100 pytest tests (`tests/`).
- Full docs (`docs/`), portfolio README, CLAUDE.md, Power BI dashboard
  design doc (`dashboard/README.md`).

## What is currently working

- `python scripts/run_sample_pipeline.py` — runs the full pipeline
  offline against fixtures, $0 cost, exits 0.
- `streamlit run app/streamlit_app.py` — all 9 pages verified to render
  with no errors (headless run + Playwright check).
- `python scripts/test_live_discovery.py` — exits cleanly with a clear
  message when no `ANTHROPIC_API_KEY` is set (expected current state).

## Tests that pass

```
python -m pytest -q
```
**104 passed** (as of last run this session). Covers normalization,
skill matching, career-family classification, relevance scoring,
completeness/confidence gating, job fit (incl. hard requirements, no
invented required_level), skill gap, skill unlock, achievable fit,
dedup, portfolio gap solver, apply classifier, deterministic +
Anthropic + LLM-extraction fixture parsing, cost guard, SQLite
persistence, and a full e2e pipeline run.

## Unfinished items

- **Live API validation has never been run** — no `ANTHROPIC_API_KEY`
  was available during development. `src/collection/anthropic_provider.py`
  is implemented against Anthropic's *documented* Web Search response
  shape and unit-tested against a hand-built fixture only.
- No `.pbix` file — `dashboard/README.md` documents the intended Power BI
  star schema/DAX design only (this environment can't run Power BI Desktop).
- No CI workflow configured (tests are run manually via `pytest`).

## Known bugs

None known as of last full test run — all 104 tests pass and both CLI
scripts + the Streamlit app were manually verified working in this
session. If new issues surface, log them here before fixing.

## Git / branch state

- Primary development branch: `claude/trusting-allen-gvygk3` (10 commits,
  clean working tree).
- `main` branch was created on GitHub from the same commit history so
  future PRs have a base branch to target. As of this checkpoint, `main`
  and `claude/trusting-allen-gvygk3` point to the same commit.
- **Action needed from the repo owner:** GitHub's default branch is
  likely still unset or pointing elsewhere — see the session's final
  message for whether it needs to be changed to `main` manually in
  GitHub repo settings.

## Exact next task

Live API validation (only when an `ANTHROPIC_API_KEY` becomes available):
run the first live discovery milestone and verify/fix the response
parser against real output.

## Exact command(s) to run next

```bash
# 1. Add your key
cp .env.example .env
echo 'ANTHROPIC_API_KEY=sk-ant-...' >> .env

# 2. Run the first live milestone (3 queries only, budget-guarded)
python scripts/test_live_discovery.py

# 3. If the real response shape differs from what's assumed, update:
#    src/collection/anthropic_provider.py (parse_web_search_response)
#    data/fixtures/anthropic_web_search_response_sample.json (fixture)
#    tests/test_anthropic_provider_parser.py (tests)

# 4. Re-run the full suite to confirm nothing broke:
python -m pytest -q
```
