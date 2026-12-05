"""Editable assumptions.

Cited values start from a sentence in a source. Everything else is a project
assumption and is labelled as one. Overriding a cited value keeps the citation
and records the override.
"""

from __future__ import annotations

from bridge_power.models import Assumption
from bridge_power.sources import WKK_LEAD_SENTENCE, WKK_SCOPE_SENTENCE

# Whole months. The barometer says "more than three years", not a delivery date.
WKK_CITED_MINIMUM_MONTHS = 36.0


def catalog() -> list[Assumption]:
    return [
        Assumption(
            id="unserved_fraction_red",
            label="Unserved fraction when the colour is red",
            value=1.0,
            unit="fraction of peak",
            minimum=0,
            maximum=1,
            basis="project_assumption",
            detail=(
                "Red is colour code 3 in the capacity map. It is not a measurement "
                "of zero firm capacity. The default sizes the bridge for the full requested peak."
            ),
        ),
        Assumption(
            id="unserved_fraction_orange",
            label="Unserved fraction when the colour is orange",
            value=0.5,
            unit="fraction of peak",
            minimum=0,
            maximum=1,
            basis="project_assumption",
            detail="Orange is colour code 2. The default covers half the requested peak. Edit it.",
        ),
        Assumption(
            id="unserved_fraction_yellow",
            label="Unserved fraction when the colour is yellow",
            value=0.0,
            unit="fraction of peak",
            minimum=0,
            maximum=1,
            basis="project_assumption",
            detail="Yellow is colour code 1. The default does not size a bridge.",
        ),
        Assumption(
            id="unserved_fraction_transparent",
            label="Unserved fraction when the colour is transparent",
            value=0.0,
            unit="fraction of peak",
            minimum=0,
            maximum=1,
            basis="project_assumption",
            detail="Transparent is colour code 0. The default does not size a bridge.",
        ),
        Assumption(
            id="unserved_fraction_unknown",
            label="Unserved fraction when the colour is missing",
            value=0.0,
            unit="fraction of peak",
            minimum=0,
            maximum=1,
            basis="project_assumption",
            detail="Used when the snapshot has no colour. The default does not size a bridge.",
        ),
        Assumption(
            id="bess_share_of_unserved",
            label="Battery power as a share of unserved peak",
            value=0.25,
            unit="fraction",
            minimum=0,
            maximum=1,
            basis="project_assumption",
            detail=(
                "The battery is a short block beside the genset. It is not extra firm "
                "capacity stacked on the genset."
            ),
        ),
        Assumption(
            id="bess_duration_h",
            label="Battery duration",
            value=2.0,
            unit="h",
            minimum=0.25,
            maximum=24,
            basis="project_assumption",
            detail="Usable energy is battery kW times this duration.",
        ),
        Assumption(
            id="bess_depth_of_discharge",
            label="Battery depth of discharge",
            value=0.9,
            unit="fraction",
            minimum=0.5,
            maximum=1,
            basis="project_assumption",
            detail="Nameplate kWh is usable kWh divided by this depth of discharge.",
        ),
        Assumption(
            id="genset_share_of_unserved",
            label="Genset power as a share of unserved peak",
            value=1.0,
            unit="fraction",
            minimum=0,
            maximum=1,
            basis="project_assumption",
            detail="Default: the genset covers the whole unserved peak.",
        ),
        Assumption(
            id="bess_lead_months",
            label="Battery lead time",
            value=12,
            unit="months",
            minimum=0,
            maximum=120,
            basis="project_assumption",
            detail=(
                "No battery lead time was taken from the sources read for this MVP. "
                "Twelve months is a placeholder."
            ),
        ),
        Assumption(
            id="genset_lead_months",
            label="Genset lead time",
            value=9,
            unit="months",
            minimum=0,
            maximum=120,
            basis="project_assumption",
            detail=(
                "No genset lead time was taken from the sources read for this MVP. "
                "Nine months is a placeholder."
            ),
        ),
        Assumption(
            id="wkk_electric_share_of_unserved",
            label="WKK electric power as a share of unserved peak",
            value=0.6,
            unit="fraction",
            minimum=0,
            maximum=1,
            basis="project_assumption",
            detail="The remainder of the unserved peak is covered by a short battery in the hybrid row.",
        ),
        Assumption(
            id="wkk_heat_to_power",
            label="WKK heat-to-power ratio",
            value=1.0,
            unit="thermal kW per electric kW",
            minimum=0,
            maximum=3,
            basis="project_assumption",
            detail=(
                "Not taken from the WKK barometer. The barometer is used only for the "
                "lead-time sentence."
            ),
        ),
        Assumption(
            id="wkk_bess_duration_h",
            label="Hybrid battery duration above the WKK",
            value=1.0,
            unit="h",
            minimum=0.25,
            maximum=24,
            basis="project_assumption",
            detail="Sizes the battery on the electrical remainder, using the same depth of discharge.",
        ),
        Assumption(
            id="wkk_lead_months_min",
            label="WKK lead time, cited minimum",
            value=WKK_CITED_MINIMUM_MONTHS,
            unit="months",
            minimum=0,
            maximum=120,
            basis="cited",
            source_id="wkk_barometer",
            detail=WKK_LEAD_SENTENCE + " " + WKK_SCOPE_SENTENCE + " Open-ended: the report says more than three years.",
        ),
    ]


def by_id(items: list[Assumption]) -> dict[str, Assumption]:
    return {item.id: item for item in items}


def apply_overrides(
    overrides: dict[str, float],
) -> tuple[list[Assumption], list[str]]:
    """Return the catalog with user values applied, and human-readable notes."""
    base = catalog()
    known = {item.id for item in base}
    unknown = sorted(set(overrides) - known)
    if unknown:
        joined = ", ".join(unknown)
        raise ValueError(f"Unknown assumption: {joined}")
    notes: list[str] = []
    updated: list[Assumption] = []
    for item in base:
        if item.id not in overrides:
            updated.append(item)
            continue
        value = float(overrides[item.id])
        if value < item.minimum or value > item.maximum:
            raise ValueError(
                f"{item.id} must be between {item.minimum} and {item.maximum}"
            )
        changed = value != item.value
        updated.append(item.model_copy(update={"value": value, "overridden": changed}))
        if changed and item.basis == "cited":
            notes.append(
                f"{item.label} was {item.value:g} {item.unit} from the cited source. "
                f"The run uses {value:g}, an override."
            )
        elif changed:
            notes.append(f"{item.label} set to {value:g} {item.unit}.")
    return updated, notes


def value(items: list[Assumption], assumption_id: str) -> float:
    return by_id(items)[assumption_id].value


def fraction_for_status(items: list[Assumption], status: str | None) -> float:
    key = {
        "red": "unserved_fraction_red",
        "orange": "unserved_fraction_orange",
        "yellow": "unserved_fraction_yellow",
        "transparent": "unserved_fraction_transparent",
    }.get(status or "", "unserved_fraction_unknown")
    return value(items, key)
