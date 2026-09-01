from __future__ import annotations

import pandas as pd
import streamlit as st

from common import family_name, load_pipeline_result, render_mode_banner, skill_name

st.set_page_config(page_title="Skill Gap", page_icon="🧩", layout="wide")
st.title("🧩 Skill Gap")
render_mode_banner()
st.caption(
    "Recurring missing skills across sufficiently-enriched jobs, aggregated by frequency and importance. "
    "Only jobs with real structured requirements are counted — never a bare snippet."
)

result = load_pipeline_result()
gaps = result.skill_gaps

if not gaps:
    st.info("No skill gaps to show yet — no jobs have sufficient structured requirement data in this sample.")
else:
    rows = [
        {
            "Skill": skill_name(g.skill_id),
            "Required in # jobs": g.required_count,
            "Preferred in # jobs": g.preferred_count,
            "Frequency": round(g.frequency, 2),
            "Career families": ", ".join(family_name(f) for f in g.career_family_ids),
            "Example jobs": ", ".join(g.example_job_ids),
        }
        for g in gaps
    ]
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Most recurring required-skill gaps")
    top = df.head(12).set_index("Skill")["Required in # jobs"]
    st.bar_chart(top)

    st.caption(f"Based on {gaps[0].total_jobs_considered} sufficiently-enriched job(s) in the current sample.")
