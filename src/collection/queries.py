from __future__ import annotations

from functools import lru_cache

from src.collection.base import QueryConfig
from src.config.settings import load_queries_config


@lru_cache(maxsize=1)
def load_all_queries() -> list[QueryConfig]:
    """All queries in the taxonomy (both tiers) — i.e. EXPANDED mode."""
    cfg = load_queries_config()
    return [
        QueryConfig(
            id=q["id"],
            career_family=q["career_family"],
            language=q["language"],
            text=q["text"],
            target_sources=q.get("target_sources", []),
            tier=q.get("tier", "core"),
        )
        for q in cfg["queries"]
    ]


def load_core_queries() -> list[QueryConfig]:
    """Compact, high-value query set — the DEFAULT for any live run.

    Never automatically widens to the full taxonomy; callers must
    explicitly ask for `load_all_queries()` (EXPANDED) to run more.
    """
    return [q for q in load_all_queries() if q.tier == "core"]


def load_expanded_queries() -> list[QueryConfig]:
    """Full taxonomy (superset of CORE). Never run automatically — see
    docs/data-sources.md "Search design: CORE vs EXPANDED".
    """
    return load_all_queries()


def load_first_live_test_queries() -> list[QueryConfig]:
    cfg = load_queries_config()
    ids = cfg.get("first_live_test_query_ids", [])
    all_queries = {q.id: q for q in load_all_queries()}
    return [all_queries[i] for i in ids if i in all_queries]
