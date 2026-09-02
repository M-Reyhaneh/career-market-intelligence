# CLAUDE.md — project rules for future sessions

AI Career Market Intelligence & Job Fit Engine. Stable rules only — no
task-specific instructions belong here.

## Non-negotiable product invariants

- **Never treat a search snippet as full job requirements.** Structured
  `JobSkillRequirement` rows only come from text under an explicit
  Required/Preferred section (or an LLM extraction pass), never from
  parsing a bare snippet. See `docs/data-quality.md`.
- **Keep Discovery Relevance, Current Job Fit, and Near-Term Achievable
  Fit conceptually and computationally separate.** Never collapse them
  into one score. See `docs/scoring.md`.
- **Never invent a `required_level`** for a skill requirement the job
  posting doesn't explicitly state a bar for.
- **Never claim market-size facts** ("there are X Data Scientist jobs in
  Iran") from discovered-sample data. Always frame as "in the current
  discovered sample..." with the sample size shown. Career Path
  *Snapshot*, never "market opportunity score."
- **Category vs. skill:** a skill's `category` (e.g. `bi_analytics`) is
  for grouping/analysis only — never add both a skill match and its
  category as separate fit evidence (double-counting).
- **Skill Unlock and Near-Term Achievable Fit are simulations.** Never
  phrase their output as a causal guarantee ("learning X unlocks Y" is
  wrong; "simulating X as acquired unlocks Y in the current sample" is
  right).

## Engineering rules

- **Minimize paid/metered API usage.** Any new code path that calls a live
  discovery provider (Tavily, the default — or the optional Anthropic Web
  Search / LLM extraction path) must go through
  `src/utils/cost_guard.py`'s `BudgetGuard` first. No uncontrolled loops
  that call a live provider. Live discovery defaults to the compact CORE
  query set (`src/collection/queries.py:load_core_queries`); the full
  EXPANDED taxonomy must never run automatically — only via explicit,
  deliberate opt-in.
- **Keep the offline/sample mode working at all times.** `DISCOVERY_MODE=
  fixture` (the default) must always be enough to run
  `scripts/run_sample_pipeline.py` and the Streamlit app with zero
  network calls and zero cost. Don't add a required live dependency.
- **Prefer deterministic logic over LLM calls** wherever a rule-based
  approach is workable. LLM extraction is a narrow, optional refinement,
  never a load-bearing dependency.
- **Config over hard-coding.** Weights, thresholds, skill taxonomy,
  career-family taxonomy, discovery queries, and project templates live in
  `data/config/*.yaml`, not scattered through Python. Add new taxonomy
  entries there, not as inline dicts in scoring code.
- **Run tests after any change to scoring/analysis/extraction/normalization
  logic:** `python -m pytest -q`. Don't consider a change to
  `src/scoring`, `src/analysis`, `src/extraction`, or `src/normalization`
  done until the suite passes.
- **Keep secrets out of git.** `.env` is gitignored; never commit an API
  key, and never print `settings.anthropic_api_key` directly — use
  `Settings.safe_repr()` or an explicit "SET"/"NOT SET" check.
- **Avoid unnecessary dependencies.** The stack is intentionally small
  (pydantic, PyYAML, pandas, streamlit, anthropic, pytest). Don't add a
  new framework/library without a clear, specific need.
- **Update docs when architecture changes materially.** If you change a
  scoring model, a completeness rule, or the module layout, update the
  relevant file in `docs/` in the same change — don't let docs drift from
  code.
- **No committed real job-posting text.** Sample/fixture data must stay
  synthetic and clearly labeled as such (see `docs/data-quality.md`). Any
  live-mode capture goes to the gitignored `data/live_captures/`, reviewed
  and minimized by a human before ever being promoted into
  `data/fixtures/`.
