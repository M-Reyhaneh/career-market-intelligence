from __future__ import annotations

import pandas as pd
import streamlit as st

from common import COMPLETENESS_LABEL, completeness_label, family_name, load_pipeline_result, render_mode_banner

st.set_page_config(page_title="Job Explorer", page_icon="🔎", layout="wide")
st.title("🔎 Job Explorer")
render_mode_banner()

result = load_pipeline_result()
jobs = result.jobs

primary_family_by_job = {}
for c in result.career_family_classifications:
    if c.is_primary:
        primary_family_by_job[c.job_id] = c.family_id

all_families = sorted({f for f in primary_family_by_job.values()})
all_sources = sorted({j.source for j in jobs})
all_locations = sorted({j.location for j in jobs if j.location})
all_completeness = sorted({j.completeness.value for j in jobs})
all_activity = sorted({j.activity_status.value for j in jobs})

with st.sidebar:
    st.header("Filters")
    sel_families = st.multiselect("Career family", all_families, format_func=family_name)
    sel_sources = st.multiselect("Source", all_sources)
    sel_locations = st.multiselect("Location", all_locations)
    sel_completeness = st.multiselect("Data completeness", all_completeness, format_func=lambda v: COMPLETENESS_LABEL.get(v, v))
    sel_activity = st.multiselect("Activity status", all_activity)
    min_fit = st.slider("Minimum Current Fit (jobs without a computed fit are excluded by this filter)", 0, 100, 0)
    title_query = st.text_input("Title contains")

rows = []
for job in jobs:
    if sel_families and primary_family_by_job.get(job.id) not in sel_families:
        continue
    if sel_sources and job.source not in sel_sources:
        continue
    if sel_locations and job.location not in sel_locations:
        continue
    if sel_completeness and job.completeness.value not in sel_completeness:
        continue
    if sel_activity and job.activity_status.value not in sel_activity:
        continue
    if title_query and title_query.lower() not in job.title.lower():
        continue
    fit = result.fit_scores.get(job.id)
    if min_fit > 0 and (fit is None or fit.total < min_fit):
        continue

    rows.append(
        {
            "Job ID": job.id,
            "Title": job.title,
            "Company": job.company,
            "Source": job.source,
            "Location": job.location,
            "Career family": family_name(primary_family_by_job.get(job.id, "")),
            "Completeness": completeness_label(job.completeness),
            "Relevance": round(result.relevance_scores[job.id].total, 1),
            "Current Fit": round(fit.total, 1) if fit else None,
            "Activity": job.activity_status.value,
        }
    )

st.caption(f"{len(rows)} job(s) match the current filters (of {len(jobs)} discovered).")
df = pd.DataFrame(rows)
st.dataframe(df, use_container_width=True, hide_index=True)

if rows:
    st.info("Open **Job Detail** and paste a Job ID from this table to see the full breakdown.")
