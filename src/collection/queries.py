from __future__ import annotations

from functools import lru_cache

from src.collection.base import QueryConfig
from src.config.settings import load_queries_config


@lru_cache(maxsize=1)
def load_all_queries() -> list[QueryConfig]:
    cfg = load_queries_config()
    return [
        QueryConfig(
            id=q["id"],
            career_family=q["career_family"],
            language=q["language"],
            text=q["text"],
            target_sources=q.get("target_sources", []),
        )
        for q in cfg["queries"]
    ]


def load_first_live_test_queries() -> list[QueryConfig]:
    cfg = load_queries_config()
    ids = cfg.get("first_live_test_query_ids", [])
    all_queries = {q.id: q for q in load_all_queries()}
    return [all_queries[i] for i in ids if i in all_queries]
