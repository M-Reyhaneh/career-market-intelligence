"""Central runtime configuration.

Loads environment variables (via python-dotenv, if a .env file exists) and
exposes typed settings plus cached loaders for the YAML config files under
``data/config``. Every module that needs a weight, threshold, taxonomy, or
budget number should go through here rather than hard-coding it.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - dotenv is a declared dependency
    load_dotenv = None

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "data" / "config"

if load_dotenv is not None:
    load_dotenv(REPO_ROOT / ".env", override=False)


def _env_str(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    """Typed view over environment configuration.

    Reads env vars fresh at construction time so tests can monkeypatch
    ``os.environ`` and call ``Settings()`` directly instead of relying on
    the process-wide cached singleton.
    """

    anthropic_api_key: str = field(default_factory=lambda: _env_str("ANTHROPIC_API_KEY", ""))
    anthropic_model: str = field(default_factory=lambda: _env_str("ANTHROPIC_MODEL", "claude-sonnet-5"))
    discovery_mode: str = field(default_factory=lambda: _env_str("DISCOVERY_MODE", "fixture"))

    # Which engine backs DISCOVERY_MODE=live. "tavily" is the default and
    # does NOT require a paid Anthropic API key — see docs/data-sources.md.
    # "anthropic" remains available (src/collection/anthropic_provider.py)
    # but is optional, never required for the core product to work.
    discovery_provider: str = field(default_factory=lambda: _env_str("DISCOVERY_PROVIDER", "tavily"))
    tavily_api_key: str = field(default_factory=lambda: _env_str("TAVILY_API_KEY", ""))
    max_search_results: int = field(default_factory=lambda: _env_int("MAX_SEARCH_RESULTS", 5))
    tavily_search_depth: str = field(default_factory=lambda: _env_str("TAVILY_SEARCH_DEPTH", "basic"))

    project_api_budget_usd: float = field(default_factory=lambda: _env_float("PROJECT_API_BUDGET_USD", 3.00))
    # Total live searches allowed per run, across whichever provider is
    # active. Bumped from the original Anthropic-only budget (3, sized for
    # a ~$3 total spend target) to comfortably cover one full CORE query
    # pass (~14 queries) now that Tavily's free-tier credits are the
    # default live path — see docs/decisions.md.
    max_web_search_uses: int = field(default_factory=lambda: _env_int("MAX_WEB_SEARCH_USES", 15))
    max_jobs_for_llm_extraction: int = field(default_factory=lambda: _env_int("MAX_JOBS_FOR_LLM_EXTRACTION", 6))
    max_llm_calls_per_run: int = field(default_factory=lambda: _env_int("MAX_LLM_CALLS_PER_RUN", 6))

    db_backend: str = field(default_factory=lambda: _env_str("DB_BACKEND", "sqlite"))
    sqlite_path: str = field(default_factory=lambda: _env_str("SQLITE_PATH", "data/dev.db"))
    postgres_dsn: str = field(default_factory=lambda: _env_str("POSTGRES_DSN", ""))

    log_level: str = field(default_factory=lambda: _env_str("LOG_LEVEL", "INFO"))

    @property
    def has_live_api_key(self) -> bool:
        """True if the Anthropic key specifically is set (legacy name,
        kept for the optional Anthropic provider path).
        """
        return bool(self.anthropic_api_key.strip())

    @property
    def has_tavily_key(self) -> bool:
        return bool(self.tavily_api_key.strip())

    @property
    def has_any_live_key(self) -> bool:
        return self.has_tavily_key or self.has_live_api_key

    @property
    def sqlite_full_path(self) -> Path:
        p = Path(self.sqlite_path)
        return p if p.is_absolute() else REPO_ROOT / p

    def safe_repr(self) -> str:
        """A representation safe to log — never includes a raw API key."""
        anthropic_state = "SET" if self.has_live_api_key else "NOT SET"
        tavily_state = "SET" if self.has_tavily_key else "NOT SET"
        return (
            f"Settings(discovery_mode={self.discovery_mode!r}, discovery_provider={self.discovery_provider!r}, "
            f"tavily_api_key={tavily_state}, anthropic_api_key={anthropic_state}, "
            f"anthropic_model={self.anthropic_model!r}, "
            f"db_backend={self.db_backend!r}, budget_usd={self.project_api_budget_usd})"
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


@lru_cache(maxsize=None)
def _load_yaml(relative_path: str) -> Any:
    path = CONFIG_DIR / relative_path
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_skills_config() -> list[dict]:
    return _load_yaml("skills.yaml")


def load_career_families_config() -> list[dict]:
    return _load_yaml("career_families.yaml")


def load_queries_config() -> dict:
    return _load_yaml("queries.yaml")


def load_scoring_config() -> dict:
    return _load_yaml("scoring.yaml")


def load_project_templates_config() -> list[dict]:
    return _load_yaml("project_templates.yaml")


def clear_config_cache() -> None:
    """Used by tests that mutate config files on disk mid-run."""
    _load_yaml.cache_clear()
    get_settings.cache_clear()
