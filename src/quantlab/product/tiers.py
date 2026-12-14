"""Feature tiers for marketable packaging.

Memo  — default commercial product (client packs, risk, paper checks)
Research — advanced engines (optimize, simulate, walk-forward, live adapters UI)
"""

from __future__ import annotations

import os
from enum import Enum


class ProductTier(str, Enum):
    MEMO = "memo"
    RESEARCH = "research"


RESEARCH_FEATURES = frozenset({
    "optimize",
    "simulate",
    "walk_forward",
    "signal_store",
    "live_broker",
    "attribution_advanced",
})


def current_tier() -> ProductTier:
    """Default product is Memo. Set QUANTLAB_TIER=research to unlock advanced CLI help copy."""
    raw = os.environ.get("QUANTLAB_TIER", "memo").strip().lower()
    if raw in ("research", "pro", "full", "all"):
        return ProductTier.RESEARCH
    return ProductTier.MEMO


def require_research(feature: str) -> None:
    """No hard block by default — Research features remain available."""
    return None
