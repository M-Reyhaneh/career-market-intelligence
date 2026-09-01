from __future__ import annotations

import pandas as pd
import streamlit as st

from common import apply_label, confidence_badge, family_name, load_pipeline_result, render_mode_banner

st.set_page_config(page_title="My Best Matches", page_icon="🏆", layout="wide")
st.title("🏆 My Best Matches")
render_mode_banner()
st.caption(
    "Ranked by a transparent combination of Current Fit, Discovery Relevance, freshness, and confidence — "
    "not fit alone. See the composite formula below the table."
)

result = load_pipeline_result()

FRESHNESS_BONUS = {"confirmed_active": 10, "probably_active": 4, "unknown": 0, "closed": -50}
CONFIDENCE_BONUS = {"high": 6, "medium": 2, "low": 0}

primary_family_by_job = {c.job_id: c.family_id for c in result.career_family_classifications if c.is_primary}

rows = []
for job_id, fit in result.fit_scores.items():
    job = next(j for j in result.jobs if j.id == job_id)
    relevance = result.relevance_scores[job_id].total
    apply_rec = result.apply_classifications[job_id]
    composite = (
        0.55 * fit.total
        + 0.20 * relevance
        + FRESHNESS_BONUS.get(job.activity_status.value, 0)
        + CONFIDENCE_BONUS.get(fit.confidence.value, 0)
    )
    rows.append(
        {
            "job_id": job_id,
            "Title": job.title,
            "Company": job.company,
            "Career family": family_name(primary_family_by_job.get(job_id, "")),
            "Current Fit": round(fit.total, 1),
            "Relevance": round(relevance, 1),
            "Activity": job.activity_status.value,
            "Confidence": confidence_badge(fit.confidence),
            "Composite score": round(composite, 1),
            "Recommendation": apply_label(apply_rec.recommendation),
        }
    )

df = pd.DataFrame(rows).sort_values("Composite score", ascending=False)
st.dataframe(df.drop(columns=["job_id"]), use_container_width=True, hide_index=True)

with st.expander("How is 'Composite score' calculated?"):
    st.markdown(
        """
        `composite = 0.55 × Current Fit + 0.20 × Discovery Relevance + freshness bonus + confidence bonus`

        - **Freshness bonus:** confirmed_active +10, probably_active +4, unknown +0, closed −50
        - **Confidence bonus:** high +6, medium +2, low +0

        This is a *ranking* heuristic for this page only — it is never used as the Current Job Fit
        score shown elsewhere, which stays a pure, unweighted-by-freshness competency match.
        """
    )

if not df.empty:
    top = df.iloc[0]
    st.success(f"Top current recommendation: **{top['Title']}** at {top['Company']} — {top['Recommendation']}")
