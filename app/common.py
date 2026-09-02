"""Shared helpers for the Streamlit app.

Loads the pipeline once per session (st.cache_resource) so every page reads
the same in-memory result instead of re-running discovery/scoring per page
load. All pages import from here rather than duplicating lookups.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st  # noqa: E402

from src.config.settings import get_settings, load_career_families_config, load_skills_config  # noqa: E402
from src.pipeline import PipelineResult, run_pipeline, run_real_sample_pipeline  # noqa: E402

CONFIDENCE_COLOR = {"high": "🟢", "medium": "🟡", "low": "🔴"}
COMPLETENESS_LABEL = {
    "discovery_only": "Discovery only",
    "partially_enriched": "Partially enriched",
    "substantially_enriched": "Substantially enriched",
    "full_requirements_available": "Full requirements available",
}
APPLY_LABEL = {
    "apply_now": "✅ Apply now",
    "apply_and_build_concurrently": "🔧 Apply + build concurrently",
    "build_quick_proof_first": "🛠️ Build quick proof first",
    "longer_term": "📅 Longer-term target",
}


@st.cache_data
def _skill_names() -> dict[str, str]:
    return {s["id"]: s["name"] for s in load_skills_config()}


@st.cache_data
def _family_names() -> dict[str, str]:
    return {f["id"]: f["name"] for f in load_career_families_config()}


def skill_name(skill_id: str) -> str:
    return _skill_names().get(skill_id, skill_id)


def family_name(family_id: str) -> str:
    return _family_names().get(family_id, family_id)


@st.cache_resource(show_spinner="Running sample pipeline (offline, $0 cost)...")
def _load_synthetic_sample() -> PipelineResult:
    settings = get_settings()
    return run_pipeline(settings=settings, discovery_mode="fixture")


@st.cache_resource(show_spinner="Loading real market sample (tracked fixture, $0 cost, no live calls)...")
def _load_real_market_sample() -> PipelineResult:
    return run_real_sample_pipeline()


@st.cache_resource
def _data_source_state() -> dict:
    """Process-wide (NOT per-session) holder for the sidebar data-source
    choice. Streamlit's `pages/`-folder multipage navigation does a full
    browser navigation on every sidebar page click, which starts a brand
    new session — so `st.session_state` (session-scoped) can't carry the
    toggle from one page to the next. `st.cache_resource` objects are
    shared across the whole server process instead of per-session, which
    is exactly what's needed here: this returns the SAME dict on every
    call (any page, any session), so writing to it on one page is visible
    on the next. Fine for this single-operator portfolio/demo app; a
    multi-user deployment would need a per-session-safe mechanism instead.
    """
    return {"value": "sample"}


def load_pipeline_result() -> PipelineResult:
    """Dispatches on the sidebar data-source toggle (see `render_mode_banner`).

    Both branches are cached independently (`st.cache_resource`), so
    switching back and forth never re-runs either pipeline.
    """
    if _data_source_state()["value"] == "real":
        return _load_real_market_sample()
    return _load_synthetic_sample()


def confidence_badge(confidence) -> str:
    value = confidence.value if hasattr(confidence, "value") else str(confidence)
    return f"{CONFIDENCE_COLOR.get(value, '⚪')} {value.title()} confidence"


def completeness_label(completeness) -> str:
    value = completeness.value if hasattr(completeness, "value") else str(completeness)
    return COMPLETENESS_LABEL.get(value, value)


def apply_label(recommendation) -> str:
    value = recommendation.value if hasattr(recommendation, "value") else str(recommendation)
    return APPLY_LABEL.get(value, value)


def render_mode_banner() -> None:
    state = _data_source_state()
    options = ["sample", "real"]

    selected = st.sidebar.radio(
        "Data source",
        options=options,
        index=options.index(state["value"]),
        format_func=lambda v: "📦 Sample / synthetic data" if v == "sample" else "🌐 Real market sample (Tavily)",
        key="data_source_choice",
        help=(
            "Sample: fully synthetic, offline fixture data. Real market sample: a tracked, "
            "sanitized capture of one real live Tavily discovery pass (see Data Quality / About)."
        ),
    )
    state["value"] = selected

    if selected == "real":
        st.info(
            "🌐 **Real discovered sample — NOT a market census.** Replayed from a tracked, sanitized "
            "capture of one live Tavily discovery pass (8 queries, jobinja.ir + jobvision.ir) plus a "
            "small compliant enrichment pass over a handful of pilot jobs — $0 cost, no live calls this "
            "run. Every figure here means \"within this current real discovered sample,\" never a "
            "market-size claim. See the Data Quality / About page.",
            icon="🌐",
        )
        return

    settings = get_settings()
    if settings.discovery_mode == "live":
        st.info("🔴 LIVE mode configured — this run may call the real Anthropic API and incur cost.")
    else:
        st.caption(
            f"📦 Sample data mode (`DISCOVERY_MODE={settings.discovery_mode}`) — offline fixtures, $0 cost. "
            "See the Data Quality / About page for what this means."
        )
