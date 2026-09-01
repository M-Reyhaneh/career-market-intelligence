from __future__ import annotations

import streamlit as st

from common import apply_label, completeness_label, confidence_badge, family_name, load_pipeline_result, render_mode_banner, skill_name

st.set_page_config(page_title="Job Detail", page_icon="📄", layout="wide")
st.title("📄 Job Detail")
render_mode_banner()

result = load_pipeline_result()
jobs_by_id = {j.id: j for j in result.jobs}

options = sorted(jobs_by_id.keys(), key=lambda jid: -result.relevance_scores[jid].total)
default_index = 0
job_id = st.selectbox(
    "Select a job",
    options,
    index=default_index,
    format_func=lambda jid: f"{jobs_by_id[jid].title} — {jobs_by_id[jid].company} ({jid})",
)

job = jobs_by_id[job_id]
relevance = result.relevance_scores[job_id]
fit = result.fit_scores.get(job_id)
near_term = result.near_term_fits.get(job_id)
apply_rec = result.apply_classifications.get(job_id)
primary_family = next((c.family_id for c in result.career_family_classifications if c.job_id == job_id and c.is_primary), None)

st.header(job.title)
st.caption(f"{job.company} — {job.location or 'location unspecified'} — {job.source} — [{job.source_url}]({job.source_url})")

col1, col2, col3 = st.columns(3)
col1.metric("Discovery Relevance", f"{relevance.total:.0f}/100")
col2.metric("Data completeness", completeness_label(job.completeness))
col3.metric("Career family", family_name(primary_family) if primary_family else "—")

st.divider()

if fit is None:
    st.warning(
        "**No precise Current Job Fit is shown for this job.** Its data completeness "
        f"(`{job.completeness.value}`) or lack of structured requirements means we don't have "
        "enough real information — only a search snippet — to responsibly score it. "
        f"Discovery Relevance ({relevance.total:.0f}/100) reflects how worth investigating it looks."
    )
    if job.snippet:
        st.markdown(f"**Snippet:** {job.snippet}")
else:
    left, right = st.columns([2, 1])
    with left:
        st.subheader("Current Job Fit")
        st.metric("Total", f"{fit.total:.0f}/100", help=fit.explanation)
        st.caption(confidence_badge(fit.confidence))
        st.markdown(f"**Interpretation:** {fit.interpretation.replace('_', ' ')}")

        st.markdown("**Component breakdown**")
        comp = fit.components
        st.progress(min(1.0, comp.required_competencies / 100), text=f"Required competencies: {comp.required_competencies:.0f} (weight 45%)")
        st.progress(min(1.0, comp.preferred_competencies / 100), text=f"Preferred competencies: {comp.preferred_competencies:.0f} (weight 15%)")
        st.progress(min(1.0, comp.experience_alignment / 100), text=f"Experience alignment: {comp.experience_alignment:.0f} (weight 15%)")
        st.progress(min(1.0, comp.education_alignment / 100), text=f"Education alignment: {comp.education_alignment:.0f} (weight 5%)")
        st.progress(min(1.0, comp.domain_alignment / 100), text=f"Domain alignment: {comp.domain_alignment:.0f} (weight 10%)")
        st.progress(min(1.0, comp.location_work_mode / 100), text=f"Location / work mode: {comp.location_work_mode:.0f} (weight 10%)")

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Matched required**")
            st.write([skill_name(s) for s in fit.matched_required_skills] or "—")
            st.markdown("**Missing required**")
            st.write([skill_name(s) for s in fit.missing_required_skills] or "—")
        with c2:
            st.markdown("**Matched preferred**")
            st.write([skill_name(s) for s in fit.matched_preferred_skills] or "—")
            st.markdown("**Missing preferred**")
            st.write([skill_name(s) for s in fit.missing_preferred_skills] or "—")

        if fit.hard_blockers:
            st.error(f"**Hard blockers:** {', '.join(skill_name(s) for s in fit.hard_blockers)}")

    with right:
        if apply_rec:
            st.subheader("Recommendation")
            st.markdown(f"### {apply_label(apply_rec.recommendation)}")
            st.caption(apply_rec.rationale)

        if near_term:
            st.subheader("Near-Term Achievable Fit (1-3 months)")
            st.metric(
                "Achievable range",
                f"{near_term.achievable_fit_low:.0f}–{near_term.achievable_fit_high:.0f}",
                delta=f"+{near_term.achievable_fit_high - near_term.current_fit:.0f} vs current",
            )
            st.caption(confidence_badge(near_term.confidence))
            if near_term.skills_to_improve:
                st.markdown("**Skills to improve:**")
                st.write([skill_name(s) for s in near_term.skills_to_improve])
            if near_term.unrealistic_blockers:
                st.warning("**Not closable in this horizon:**\n\n" + "\n\n".join(f"- {b}" for b in near_term.unrealistic_blockers))
            with st.expander("Assumptions"):
                for a in near_term.key_assumptions:
                    st.markdown(f"- {a}")

st.divider()
with st.expander("Raw requirements / responsibilities (if enriched)"):
    if job.requirements:
        for r in job.requirements:
            level = f" (level: {r.required_level.value})" if r.required_level else ""
            hard = " — HARD REQUIREMENT" if r.is_hard_requirement else ""
            st.markdown(f"- **{skill_name(r.skill_id)}** [{r.requirement_type.value}]{level}{hard}")
    else:
        st.caption("No structured requirements extracted for this job.")
    if job.responsibilities_summary:
        st.markdown(f"**Responsibilities:** {job.responsibilities_summary}")
    if job.experience_requirement_years is not None:
        st.markdown(f"**Stated experience requirement:** {job.experience_requirement_years:.0f}+ years")
    if job.education_requirement:
        st.markdown(f"**Stated education requirement:** {job.education_requirement}")
