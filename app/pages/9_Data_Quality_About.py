from __future__ import annotations

import pandas as pd
import streamlit as st

from common import load_pipeline_result, render_mode_banner
from src.config.settings import get_settings

st.set_page_config(page_title="Data Quality / About", page_icon="ℹ️", layout="wide")
st.title("ℹ️ Data Quality / About")
render_mode_banner()

settings = get_settings()
result = load_pipeline_result()

st.subheader("Sample vs. live data")
st.markdown(
    f"""
This app is currently running in **`{settings.discovery_mode}`** discovery mode.

- **Sample/fixture mode** (default): all jobs come from `data/fixtures/discovery_results.json`, a
  hand-built, synthetic dataset modeled on the *shape* of Jobinja/Jobvision listings — not scraped or
  mirrored real postings. A subset is further "enriched" with synthetic full-text descriptions
  (`data/fixtures/enriched_descriptions.json`) to exercise structured-requirement extraction. **$0 cost.**
- **Live mode**: would call the real Anthropic API Web Search tool. **LIVE WEB SEARCH IS NOT YET
  VALIDATED WITH A REAL API RESPONSE** — no `ANTHROPIC_API_KEY` has been available during development.
  See `scripts/test_live_discovery.py` and the README for how to run the first live validation.
"""
)

st.divider()
st.subheader("Methodology summary")
st.markdown(
    """
| Concept | What it answers | Kept separate from |
|---|---|---|
| **Discovery Relevance Score** | Is this discovered result worth investigating? | Current Job Fit |
| **Data Completeness** | How much do we actually know about this job? | Fit confidence |
| **Current Job Fit** | How competitive is the candidate *right now*? | Achievable Fit |
| **Near-Term Achievable Fit** | How competitive could they become in ~1-3 months? | Current Fit, Career Snapshot |
| **Skill Unlock** | Which missing skill would help the most, *if* acquired? (simulation) | Skill Gap frequency |
| **Career Path Snapshot** | How does a family look in the *current sample*? | A market-size claim |

Full detail: see `docs/scoring.md` and `docs/data-quality.md` in the repository.
"""
)

st.divider()
st.subheader("Data completeness in this run")
completeness_counts = pd.Series([j.completeness.value for j in result.jobs]).value_counts()
st.dataframe(completeness_counts.rename("Jobs").reset_index().rename(columns={"index": "Completeness"}), use_container_width=True, hide_index=True)
st.caption(
    "Jobs with completeness below 'partially_enriched', or with zero structured requirements, are never "
    "given a precise Current Job Fit score — see src/scoring/fit.py."
)

st.divider()
st.subheader("Cost tracking (this run)")
run = result.discovery_run
st.code(run.summary_line(), language=None)
if run.cost is not None and run.cost.total_cost_usd is not None:
    st.metric("Estimated cost this run", f"${run.cost.total_cost_usd:.4f}")
else:
    st.metric("Estimated cost this run", "unavailable (fixture mode — no token/search usage to report)")

st.divider()
st.subheader("Limitations")
st.markdown(
    """
- Discovery via web search (live mode) is **not a census** of the Iranian job market — it reflects
  what a search index has surfaced for a specific query set at a specific time.
- Sample-mode numbers reflect a small, hand-built, synthetic dataset for demonstration purposes only.
- Current Job Fit and Achievable Fit are deterministic, explainable estimates over structured
  requirements — they are not a guarantee of interview or hiring outcomes.
- Skill Unlock is a simulation over the same fit model, not a causal claim.
- No real personal data is used; the sample candidate profile is illustrative.
"""
)
