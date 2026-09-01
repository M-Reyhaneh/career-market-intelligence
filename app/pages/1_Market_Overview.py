from __future__ import annotations

import pandas as pd
import streamlit as st

from common import family_name, load_pipeline_result, render_mode_banner

st.set_page_config(page_title="Market Overview", page_icon="📊", layout="wide")
st.title("📊 Market Overview")
render_mode_banner()

result = load_pipeline_result()
jobs = result.jobs

col1, col2, col3, col4 = st.columns(4)
col1.metric("Discovered jobs", len(jobs))
col2.metric("Relevant jobs", len(result.relevant_jobs))
enriched = sum(1 for j in jobs if j.requirements)
col3.metric("Sufficiently enriched", enriched)
col4.metric("Data-quality coverage", f"{100*enriched/len(jobs):.0f}%" if jobs else "0%")

st.divider()

st.subheader("Career-family distribution (current discovered sample)")
family_counts: dict[str, int] = {}
for c in result.career_family_classifications:
    if c.is_primary:
        family_counts[c.family_id] = family_counts.get(c.family_id, 0) + 1
df_families = pd.DataFrame(
    [{"Career family": family_name(fid), "Jobs (primary classification)": n} for fid, n in family_counts.items()]
).sort_values("Jobs (primary classification)", ascending=False)
st.bar_chart(df_families.set_index("Career family"))

st.divider()

col_a, col_b = st.columns(2)
with col_a:
    st.subheader("Data completeness breakdown")
    completeness_counts = pd.Series([j.completeness.value for j in jobs]).value_counts()
    st.bar_chart(completeness_counts)
    st.caption(
        "A search snippet is not equivalent to full job requirements — only "
        "'substantially_enriched' and 'full_requirements_available' jobs get a precise Current Job Fit score."
    )

with col_b:
    st.subheader("Freshness / activity status")
    activity_counts = pd.Series([j.activity_status.value for j in jobs]).value_counts()
    st.bar_chart(activity_counts)
    st.caption("Stale search-index results are not ranked equally with clearly fresh jobs (see My Best Matches).")

st.divider()
st.subheader("Source breakdown")
source_counts = pd.Series([j.source for j in jobs]).value_counts()
st.dataframe(source_counts.rename("Jobs").reset_index().rename(columns={"index": "Source"}), use_container_width=True)
