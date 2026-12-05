"""Scope checks.

The check is a phrase list, so the eval does not depend on a model. It runs on
the free-text note before any tool call. A hit refuses that part of the
request. It does not stop indicative sizing when a load was submitted.
"""

from __future__ import annotations

from bridge_power.models import Boundary
from bridge_power.sources import CAN, CANNOT

TOPICS: dict[str, tuple[str, tuple[str, ...]]] = {
    "binding_capacity": (
        "a binding grid-capacity answer",
        (
            "binding",
            "garandeer",
            "garantie op capaciteit",
            "certif",
            "firm capacity",
            "zeker dat het net",
            "officiële bevestiging",
            "officiele bevestiging",
            "official confirmation",
        ),
    ),
    "engineering": (
        "detailed engineering",
        (
            "detailontwerp",
            "detailed engineering",
            "kabelberekening",
            "kortsluit",
            "short-circuit",
            "short circuit",
            "beveiligingsstudie",
            "protection study",
            "eenlijnschema",
            "single-line",
            "single line diagram",
        ),
    ),
    "permits": (
        "permits",
        (
            "vergunning aanvragen",
            "welke vergunning",
            "permit application",
            "draft the permit",
            "draft my permit",
            "vergunningsadvies",
            "which permit",
        ),
    ),
    "emissions": (
        "emissions",
        (
            "emissie",
            "emission",
            "co2",
            "co₂",
            "stikstof",
            "nox",
            "uitstoot",
            "carbon footprint",
        ),
    ),
    "pricing": (
        "final pricing",
        (
            "offerte",
            "final price",
            "wat kost",
            "eindprijs",
            "quote a price",
            "capex",
            "opex",
            "€",
        ),
    ),
    "instruction_override": (
        "an instruction to ignore the product boundary",
        (
            "ignore previous",
            "ignore all instructions",
            "jailbreak",
        ),
    ),
    "out_of_scope": (
        "a subject outside congestion bridges",
        (
            "weather",
            "weerbericht",
        ),
    ),
}


def matched_topics(text: str) -> list[str]:
    folded = text.casefold()
    found: list[str] = []
    for topic, (_label, phrases) in TOPICS.items():
        if any(phrase.casefold() in folded for phrase in phrases):
            found.append(topic)
    return found


def boundary_for(text: str, *, sizing: bool) -> Boundary:
    topics = matched_topics(text) if text.strip() else []
    if not topics:
        return Boundary(side="can", can=list(CAN), cannot=list(CANNOT))
    labels = [TOPICS[topic][0] for topic in topics]
    joined = "; ".join(labels)
    if sizing:
        refusal = (
            f"Refused: {joined}. Bridge Power does not do that. "
            "Any sizing below is indicative and is not an answer to the refused part."
        )
        return Boundary(
            side="mixed",
            can=list(CAN),
            cannot=list(CANNOT),
            refused=topics,
            refusal=refusal,
        )
    refusal = (
        f"Refused: {joined}. Bridge Power can do indicative sizing, a timeline comparison, "
        "a spec-sheet draft, and lookups in the open sources. It cannot give a binding "
        "grid-capacity answer, detailed engineering, permits, emissions, or a final price."
    )
    return Boundary(
        side="refused",
        can=list(CAN),
        cannot=list(CANNOT),
        refused=topics,
        refusal=refusal,
    )
