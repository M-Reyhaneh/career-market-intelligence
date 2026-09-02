"""Tests for the Streamlit app's Sample/Real data-source dispatch
(app/common.py). No browser needed: `load_pipeline_result()` and the
process-wide `_data_source_state()` holder are plain Python functions once
imported, so the dispatch logic is testable directly.

(The actual UI — sidebar radio, cross-page persistence, rendered banner —
was verified with a headless Playwright smoke test against a running
`streamlit run app/streamlit_app.py`; see PROJECT_STATUS.md.)
"""
from __future__ import annotations

from app.common import _data_source_state, load_pipeline_result


def test_default_data_source_is_sample():
    state = _data_source_state()
    state["value"] = "sample"
    result = load_pipeline_result()
    assert result.discovery_run.mode == "fixture"


def test_toggling_to_real_dispatches_the_real_sample_pipeline():
    state = _data_source_state()
    try:
        state["value"] = "real"
        result = load_pipeline_result()
        assert result.discovery_run.mode == "real_sample_fixture"
        assert result.discovery_run.web_searches_performed == 0
    finally:
        state["value"] = "sample"


def test_data_source_state_is_a_single_shared_object():
    """`st.cache_resource` must return the SAME dict every call — this is
    what lets the choice made on one page survive Streamlit's full-page
    navigation to the next (see app/common.py's render_mode_banner
    docstring for why session_state alone can't do this).
    """
    assert _data_source_state() is _data_source_state()
