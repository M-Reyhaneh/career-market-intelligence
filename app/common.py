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
from src.pipeline import PipelineResult, run_pipeline  # noqa: E402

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
def load_pipeline_result() -> PipelineResult:
    settings = get_settings()
    return run_pipeline(settings=settings, discovery_mode="fixture")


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
    settings = get_settings()
    if settings.discovery_mode == "live":
        st.info("🔴 LIVE mode configured — this run may call the real Anthropic API and incur cost.")
    else:
        st.caption(
            f"📦 Sample data mode (`DISCOVERY_MODE={settings.discovery_mode}`) — offline fixtures, $0 cost. "
            "See the Data Quality / About page for what this means."
        )
