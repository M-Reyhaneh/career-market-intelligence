"""Single switch point between fixture / mock / live discovery.

Changing DISCOVERY_MODE in .env (or passing `mode=` explicitly) is the
"one simple command" mentioned in the product spec for moving from
offline development to live validation.
"""
from __future__ import annotations

from src.collection.anthropic_provider import AnthropicWebSearchDiscoveryProvider
from src.collection.base import DiscoveryProvider
from src.collection.fixture_provider import FixtureDiscoveryProvider
from src.collection.mock_provider import MockDiscoveryProvider
from src.config.settings import Settings, get_settings
from src.utils.cost_guard import BudgetGuard


def build_discovery_provider(settings: Settings | None = None, run_id: str = "run", mode: str | None = None) -> DiscoveryProvider:
    settings = settings or get_settings()
    effective_mode = mode or settings.discovery_mode

    if effective_mode == "fixture":
        return FixtureDiscoveryProvider()
    if effective_mode == "mock":
        return MockDiscoveryProvider()
    if effective_mode == "live":
        guard = BudgetGuard(settings, run_id=run_id)
        return AnthropicWebSearchDiscoveryProvider(settings, guard)

    raise ValueError(f"Unknown DISCOVERY_MODE: {effective_mode!r} (expected fixture/mock/live)")
