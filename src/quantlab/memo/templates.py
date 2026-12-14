"""Opinionated memo templates buyers recognize."""

from __future__ import annotations

from typing import Any

MEMO_TEMPLATES: dict[str, dict[str, Any]] = {
    "family_office_quarterly": {
        "title": "Family Office Quarterly Portfolio Review",
        "audience": "Principals / family office investment committee",
        "sections": ["performance", "risk", "allocation", "scenarios", "assumptions", "disclaimer"],
        "tone": "conservative",
        "default_profile": "conservative",
    },
    "investment_committee": {
        "title": "Investment Committee Decision Pack",
        "audience": "Investment committee",
        "sections": ["performance", "risk", "allocation", "scenarios", "pretrade", "assumptions", "disclaimer"],
        "tone": "formal",
        "default_profile": "balanced",
    },
    "ria_client_summary": {
        "title": "Portfolio Risk & Allocation Summary",
        "audience": "Advisory client (informational)",
        "sections": ["performance", "risk", "allocation", "assumptions", "disclaimer"],
        "tone": "plain",
        "default_profile": "balanced",
    },
    "pretrade_gate": {
        "title": "Pre-Trade Risk Gate",
        "audience": "Portfolio manager / risk",
        "sections": ["allocation", "pretrade", "risk", "assumptions", "disclaimer"],
        "tone": "operational",
        "default_profile": "balanced",
    },
}


def list_templates() -> list[dict[str, str]]:
    return [
        {"id": k, "title": v["title"], "audience": v["audience"]}
        for k, v in MEMO_TEMPLATES.items()
    ]
