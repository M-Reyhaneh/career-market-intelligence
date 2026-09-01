from __future__ import annotations

import pandas as pd
import streamlit as st

from common import confidence_badge, family_name, load_pipeline_result, render_mode_banner, skill_name

st.set_page_config(page_title="Career Path Comparison", page_icon="🗺️", layout="wide")
st.title("🗺️ Career Path Comparison — Snapshot, not census")
render_mode_banner()

st.warning(
    "Discovery is a **sample** of indexed search results, not a census of the Iranian job market. "
    "Numbers below describe the current discovered sample only — sample sizes are always shown alongside "
    "any composite figure, and small samples are never hidden.",
    icon="📐",
)

result = load_pipeline_result()

rows = []
for snap in result.career_snapshots:
    rows.append(
        {
            "Career family": family_name(snap.family_id),
            "Discovered jobs": snap.discovered_job_count,
            "Sufficiently enriched": snap.sufficiently_enriched_count,
            "Median current fit": snap.median_current_fit,
            "Avg current fit": snap.average_current_fit,
            "% high-fit jobs": snap.pct_high_fit_jobs,
            "Median gap size": snap.median_gap_size,
            "Median achievable fit": snap.median_achievable_fit,
            "Sample confidence": confidence_badge(snap.sample_confidence),
        }
    )

df = pd.DataFrame(rows)
st.dataframe(df, use_container_width=True, hide_index=True)

st.divider()
st.subheader("Median Current Fit vs. Median Achievable Fit, by family")
chart_df = pd.DataFrame(
    [
        {
            "Career family": family_name(s.family_id),
            "Median Current Fit": s.median_current_fit,
            "Median Achievable Fit (1-3mo)": s.median_achievable_fit,
        }
        for s in result.career_snapshots
        if s.median_current_fit is not None
    ]
).set_index("Career family")
st.bar_chart(chart_df, stack=False)
st.caption("Bars are grouped (not stacked) — the two series are independent 0-100 scores, not additive.")

st.divider()
st.subheader("Top missing skills per family")
for snap in result.career_snapshots:
    if not snap.top_missing_skills:
        continue
    st.markdown(f"**{family_name(snap.family_id)}** ({snap.discovered_job_count} discovered, {snap.sample_confidence.value} confidence): "
                + ", ".join(skill_name(s) for s in snap.top_missing_skills))
