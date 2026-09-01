from __future__ import annotations

import json

from src.collection.anthropic_provider import build_web_search_tool, parse_web_search_response
from src.collection.base import QueryConfig
from src.config.settings import REPO_ROOT


def _load_fixture() -> dict:
    path = REPO_ROOT / "data" / "fixtures" / "anthropic_web_search_response_sample.json"
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def test_parses_jobs_from_documented_response_shape():
    response = _load_fixture()
    query = QueryConfig(id="q1", career_family="data_science", language="en", text="Data Scientist", target_sources=["jobinja", "jobvision"])
    source_for_domain = {"jobinja.ir": "jobinja", "jobvision.ir": "jobvision"}

    jobs, search_count = parse_web_search_response(response, query, source_for_domain)

    assert search_count == 1
    assert len(jobs) == 2
    assert {j.source for j in jobs} == {"jobinja", "jobvision"}
    assert all(j.source_url.startswith("https://") for j in jobs)
    assert all(j.title for j in jobs)


def test_parser_is_pure_and_deterministic():
    response = _load_fixture()
    query = QueryConfig(id="q1", career_family="data_science", language="en", text="Data Scientist", target_sources=[])
    jobs_a, _ = parse_web_search_response(response, query, {})
    jobs_b, _ = parse_web_search_response(response, query, {})
    assert [j.source_url for j in jobs_a] == [j.source_url for j in jobs_b]


def test_parser_ignores_non_result_content_blocks():
    response = {"content": [{"type": "text", "text": "no results found"}]}
    query = QueryConfig(id="q1", career_family="data_science", language="en", text="x", target_sources=[])
    jobs, search_count = parse_web_search_response(response, query, {})
    assert jobs == []
    assert search_count == 0


def test_build_web_search_tool_respects_target_sources():
    query = QueryConfig(id="q1", career_family="data_science", language="en", text="Data Scientist", target_sources=["jobinja"])
    tool = build_web_search_tool(query, max_uses=1)
    assert tool["max_uses"] == 1
    assert "jobinja.ir" in tool.get("allowed_domains", [])
