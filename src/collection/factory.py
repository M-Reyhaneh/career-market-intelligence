"""Single switch point between fixture / mock / live discovery.

Changing DISCOVERY_MODE in .env (or passing `mode=` explicitly) is the
"one simple command" mentioned in the product spec for moving from
offline development to live validation. When DISCOVERY_MODE=live,
DISCOVERY_PROVIDER picks the engine — "tavily" (default, no paid LLM
required) or "anthropic" (optional, requires ANTHROPIC_API_KEY).
"""
from __future__ import annotations

import sys

from src.collection.anthropic_provider import AnthropicWebSearchDiscoveryProvider, LiveAPIKeyMissingError
from src.collection.base import DiscoveryProvider
from src.collection.fixture_provider import FixtureDiscoveryProvider
from src.collection.mock_provider import MockDiscoveryProvider
from src.collection.tavily_provider import TavilyAPIKeyMissingError, TavilyDiscoveryProvider
from src.config.settings import Settings, get_settings
from src.utils.cost_guard import BudgetGuard


def _build_live_provider(settings: Settings, run_id: str) -> DiscoveryProvider:
    guard = BudgetGuard(settings, run_id=run_id)
    if settings.discovery_provider == "tavily":
        return TavilyDiscoveryProvider(settings, guard)
    if settings.discovery_provider == "anthropic":
        return AnthropicWebSearchDiscoveryProvider(settings, guard)
    raise ValueError(f"Unknown DISCOVERY_PROVIDER: {settings.discovery_provider!r} (expected tavily/anthropic)")


def build_discovery_provider(settings: Settings | None = None, run_id: str = "run", mode: str | None = None) -> DiscoveryProvider:
    settings = settings or get_settings()
    effective_mode = mode or settings.discovery_mode

    if effective_mode == "fixture":
        return FixtureDiscoveryProvider()
    if effective_mode == "mock":
        return MockDiscoveryProvider()
    if effective_mode == "live":
        try:
            return _build_live_provider(settings, run_id)
        except (TavilyAPIKeyMissingError, LiveAPIKeyMissingError) as exc:
            # Clean, non-fatal fallback: no live key configured for the
            # selected provider -> keep the product usable offline rather
            # than crashing. Callers that specifically want the hard error
            # (e.g. scripts/test_live_discovery.py) construct the provider
            # directly instead of going through this factory.
            print(
                f"[discovery] {exc} Falling back to DISCOVERY_MODE=fixture for this run.",
                file=sys.stderr,
            )
            return FixtureDiscoveryProvider()

    raise ValueError(f"Unknown DISCOVERY_MODE: {effective_mode!r} (expected fixture/mock/live)")
