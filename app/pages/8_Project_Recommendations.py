from __future__ import annotations

import streamlit as st

from common import family_name, load_pipeline_result, render_mode_banner, skill_name

st.set_page_config(page_title="Project Recommendations", page_icon="🛠️", layout="wide")
st.title("🛠️ Project Recommendations — Portfolio Gap Solver")
render_mode_banner()
st.caption(
    "Recurring market gaps → reusable project ideas. These target bundles of skills that show up "
    "together across multiple jobs — not a one-off project per posting."
)

result = load_pipeline_result()
recs = result.project_recommendations

EFFORT_LABEL = {
    "quick_proof": "⚡ Quick proof (~4-8 hours)",
    "micro_project": "🧱 Micro project (~1-3 days)",
    "flagship_project": "🏗️ Flagship project (~1-2 weeks)",
}

if not recs:
    st.info("No project recommendations triggered yet — not enough recurring skill-bundle gaps in this sample.")
else:
    for rec in recs:
        with st.container(border=True):
            st.subheader(rec.title)
            st.markdown(EFFORT_LABEL.get(rec.effort.value, rec.effort.value) + f"  ·  {rec.estimated_hours_range}")
            st.markdown(rec.rationale)
            st.caption(rec.expected_skill_unlock_effect)

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Skills demonstrated:**")
                st.write([skill_name(s) for s in rec.skills_demonstrated])
                st.markdown("**Target career families:**")
                st.write([family_name(f) for f in rec.target_career_family_ids])
            with c2:
                st.markdown("**Suggested deliverables:**")
                for d in rec.suggested_deliverables:
                    st.markdown(f"- {d}")
                st.markdown("**Recommended GitHub artifacts:**")
                for a in rec.recommended_github_artifacts:
                    st.markdown(f"- `{a}`")
