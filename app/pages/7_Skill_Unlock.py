from __future__ import annotations

import pandas as pd
import streamlit as st

from common import load_pipeline_result, render_mode_banner, skill_name

st.set_page_config(page_title="Skill Unlock", page_icon="🔓", layout="wide")
st.title("🔓 Skill Unlock")
render_mode_banner()

st.info(
    "This is a **simulation**, not a causal guarantee: for each missing skill, we simulate the candidate "
    "acquiring it (at working proficiency) and recompute Current Job Fit for every job that mentions it. "
    "It answers 'which missing skill would unlock the most opportunities?' — not 'learning X guarantees Y'.",
    icon="🧪",
)

result = load_pipeline_result()
unlocks = result.skill_unlocks

if not unlocks:
    st.info("No skill unlock opportunities to show yet.")
else:
    rows = [
        {
            "Skill": skill_name(u.skill_id),
            "Jobs requiring it": u.jobs_requiring_skill,
            "Solo unlock count": u.solo_unlock_count,
            "Partial help count": u.partial_help_count,
            "Avg fit improvement": u.average_fit_improvement,
        }
        for u in unlocks
    ]
    df = pd.DataFrame(rows).sort_values("Solo unlock count", ascending=False)
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Solo unlock count by skill")
    st.bar_chart(df.set_index("Skill")["Solo unlock count"])

    top = df.iloc[0] if not df.empty else None
    if top is not None and top["Solo unlock count"] > 0:
        st.success(
            f"**{top['Skill']}** alone would cross the fit threshold for "
            f"{int(top['Solo unlock count'])} job(s) in the current sample, with an average fit gain of "
            f"+{top['Avg fit improvement']:.1f} points across the {int(top['Jobs requiring it'])} job(s) that mention it."
        )
