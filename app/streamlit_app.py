"""AI Career Market Intelligence & Job Fit Engine — Streamlit app entry point.

Run with:  streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import streamlit as st

from common import load_pipeline_result, render_mode_banner

st.set_page_config(page_title="Career Market Intelligence", page_icon="🧭", layout="wide")

st.title("🧭 AI Career Market Intelligence & Job Fit Engine")
st.caption("Market data → personalization → skill prioritization → career decision support → portfolio action.")
render_mode_banner()

result = load_pipeline_result()

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Jobs discovered", len(result.jobs))
col2.metric("Relevant jobs", len(result.relevant_jobs))
col3.metric("Jobs with Current Fit", len(result.fit_scores))
best = max((f.total for f in result.fit_scores.values()), default=0)
col4.metric("Best current fit", f"{best:.0f}")
col5.metric("Career families covered", len({f.family_id for f in result.career_family_classifications}))

st.divider()

st.markdown(
    """
### What this tool answers

1. **What relevant jobs currently exist?** → *Market Overview*, *Job Explorer*
2. **Which roles fit the candidate right now?** → *My Best Matches*, *Job Detail*
3. **What skills are repeatedly missing?** → *Skill Gap*
4. **Which missing skills unlock the most opportunities?** → *Skill Unlock*
5. **Which career paths currently look strongest?** → *Career Path Comparison*
6. **What could the candidate become competitive for in 1-3 months?** → *Job Detail* (Achievable Fit), *Career Path Comparison*
7. **What should the candidate learn next, and what should they build?** → *Skill Unlock*, *Project Recommendations*
8. **Which specific jobs should be prioritized?** → *My Best Matches*

Use the sidebar to navigate. Every score on every page is explainable — click into *Job Detail* or
*Data Quality / About* to see exactly how a number was produced.
"""
)

st.divider()
st.subheader("Run summary")
st.code(result.discovery_run.summary_line(), language=None)

if result.discovery_run.mode not in ("live", "real_sample_fixture"):
    st.warning(
        "**LIVE WEB SEARCH: NOT YET VALIDATED WITH REAL API RESPONSE.** "
        "This app is currently running entirely on offline sample/fixture data. "
        "See the Data Quality / About page and README.md for details.",
        icon="⚠️",
    )
