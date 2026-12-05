"""Deterministic sizing.

The language model is not allowed to compute these figures. Rounding is
half-away-from-zero to one decimal via format, so 1.25 stays 1.3 and the
result does not depend on banker's rounding.
"""

from __future__ import annotations

from datetime import date

from bridge_power.assumptions import value
from bridge_power.models import (
    Assumption,
    Component,
    LoadProfile,
    SizedOption,
    TimelineRow,
)
from bridge_power.sources import ENEXIS_WAIT_SENTENCE, WKK_LEAD_SENTENCE, WKK_SCOPE_SENTENCE


def round1(number: float) -> float:
    sign = -1 if number < 0 else 1
    shifted = abs(number) * 10
    whole = int(shifted)
    if shifted - whole >= 0.5:
        whole += 1
    return sign * whole / 10


def months_until_january(snapshot: date, year: int) -> int:
    """Whole months from the snapshot month to January of ``year``.

    The source publishes a year, not a month. A year that is not after the
    snapshot month yields 0.
    """
    months = (year * 12 + 1) - (snapshot.year * 12 + snapshot.month)
    return max(months, 0)


def _unserved(load: LoadProfile, fraction: float) -> float:
    return round1(load.peak_kw * fraction)


def size_options(
    load: LoadProfile,
    *,
    status: str | None,
    fraction: float,
    assumptions: list[Assumption],
    snapshot: date,
    relief_year: int | None,
    supply_label: str | None,
    operator: str,
) -> list[SizedOption]:
    unserved = _unserved(load, fraction)
    depth = value(assumptions, "bess_depth_of_discharge")
    bess_kw = round1(unserved * value(assumptions, "bess_share_of_unserved"))
    bess_usable = round1(bess_kw * value(assumptions, "bess_duration_h"))
    bess_nameplate = round1(bess_usable / depth) if depth else 0.0
    genset_kw = round1(unserved * value(assumptions, "genset_share_of_unserved"))
    bess_lead = value(assumptions, "bess_lead_months")
    genset_lead = value(assumptions, "genset_lead_months")
    bridge_lead = max(bess_lead, genset_lead)

    wkk_kw = round1(unserved * value(assumptions, "wkk_electric_share_of_unserved"))
    wkk_thermal = round1(wkk_kw * value(assumptions, "wkk_heat_to_power"))
    hybrid_kw = round1(unserved - wkk_kw)
    hybrid_usable = round1(hybrid_kw * value(assumptions, "wkk_bess_duration_h"))
    hybrid_nameplate = round1(hybrid_usable / depth) if depth else 0.0
    wkk_min = value(assumptions, "wkk_lead_months_min")
    wkk_overridden = next(
        item.overridden for item in assumptions if item.id == "wkk_lead_months_min"
    )

    grid = _grid_option(
        snapshot=snapshot,
        relief_year=relief_year,
        supply_label=supply_label,
        operator=operator,
    )
    battery = SizedOption(
        id="bess_genset",
        name="BESS + genset",
        summary=(
            f"Genset {genset_kw:g} kW for the unserved peak. "
            f"Battery {bess_kw:g} kW, {bess_usable:g} kWh usable, "
            f"{bess_nameplate:g} kWh nameplate. The battery does not add firm kW."
        ),
        components=[
            Component(name="Genset", kw=genset_kw, note="Share of the unserved peak."),
            Component(
                name="Battery, usable",
                kw=bess_kw,
                kwh=bess_usable,
                note="Power times duration.",
            ),
            Component(
                name="Battery, nameplate",
                kw=bess_kw,
                kwh=bess_nameplate,
                note="Usable kWh divided by depth of discharge.",
            ),
        ],
        lead_months=bridge_lead,
        lead_open_ended=False,
        lead_basis="project_assumption",
        lead_note=(
            f"Longer of the battery placeholder ({bess_lead:g} months) and the "
            f"genset placeholder ({genset_lead:g} months). Neither figure is from a cited source."
        ),
        source_ids=["netcongestie"],
    )
    if wkk_overridden:
        wkk_basis = "project_assumption"
        wkk_note = (
            f"The cited minimum was {36:g} months ({WKK_LEAD_SENTENCE}). "
            f"This run uses an override of {wkk_min:g} months."
        )
        wkk_open = False
    else:
        wkk_basis = "cited_minimum"
        wkk_note = (
            f"{WKK_LEAD_SENTENCE} {WKK_SCOPE_SENTENCE} "
            "Counted here as more than 36 months. Not a vendor quote for this address, "
            "and not a figure for every industrial CHP."
        )
        wkk_open = True
    wkk = SizedOption(
        id="wkk_hybrid",
        name="CHP / WKK hybrid",
        summary=(
            f"WKK {wkk_kw:g} kW electric and {wkk_thermal:g} kW thermal. "
            f"Battery on the remainder: {hybrid_kw:g} kW, {hybrid_usable:g} kWh usable, "
            f"{hybrid_nameplate:g} kWh nameplate."
        ),
        components=[
            Component(name="WKK, electric", kw=wkk_kw, note="Share of the unserved peak."),
            Component(
                name="WKK, thermal",
                kw=wkk_thermal,
                note="Electric kW times the heat-to-power assumption.",
            ),
            Component(
                name="Hybrid battery, usable",
                kw=hybrid_kw,
                kwh=hybrid_usable,
                note="Remainder of the unserved peak, for the hybrid duration.",
            ),
            Component(
                name="Hybrid battery, nameplate",
                kw=hybrid_kw,
                kwh=hybrid_nameplate,
                note="Usable kWh divided by depth of discharge.",
            ),
        ],
        lead_months=wkk_min,
        lead_open_ended=wkk_open,
        lead_basis=wkk_basis,
        lead_note=wkk_note,
        source_ids=["wkk_barometer", "netcongestie"],
    )
    contracts = [
        _contract(
            option_id="blokstroom",
            name="Blokstroom",
            unserved=unserved,
            detail=(
                "Time-bounded transport is a contract, not hardware. This MVP has no "
                "open product file with a lead time or a price for Blokstroom, so none is shown."
            ),
        ),
        _contract(
            option_id="cbc",
            name="Capaciteitsbeperkingscontract",
            unserved=unserved,
            detail=(
                "A capacity-limitation contract limits offtake; it does not add firm kW. "
                "No lead time or fee from an open source is applied here."
            ),
        ),
    ]
    colour = status or "no colour"
    for option in (battery, wkk, *contracts):
        option.summary = (
            f"Unserved peak {unserved:g} kW ({fraction:g} of {load.peak_kw:g} kW, "
            f"colour {colour}). " + option.summary
        )
    return [grid, battery, wkk, *contracts]


_STATUS_EN = {
    "red": "Red",
    "orange": "Orange",
    "yellow": "Yellow",
    "transparent": "Open",
    "no_information": "Unknown",
}


def recommendation(
    options: list[SizedOption],
    *,
    relief_year: int | None,
    status: str | None,
) -> str:
    """One sentence. Finite lead times rank ahead of open-ended minimums."""

    names = {
        "bess_genset": "A battery and genset",
        "wkk_hybrid": "A WKK hybrid",
        "grid_wait": "Waiting for the grid",
    }
    colour = _STATUS_EN.get(status or "", "Unknown")
    bridges = [option for option in options if option.id in names and option.id != "grid_wait"]
    bridges.sort(key=lambda option: (option.lead_open_ended, option.lead_months is None, option.lead_months or 0))
    grid = next(option for option in options if option.id == "grid_wait")
    if relief_year is not None and grid.lead_months is not None:
        grid_bit = f"Grid relief is {relief_year}, about {grid.lead_months:g} months."
    else:
        grid_bit = "No relief year is published for this area."
    if not bridges or bridges[0].lead_months is None:
        return f"The area is {colour}. {grid_bit}"
    first = bridges[0]
    lead = (
        f"more than {first.lead_months:g} months"
        if first.lead_open_ended
        else f"{first.lead_months:g} months"
    )
    kind = "a cited minimum" if first.lead_basis == "cited_minimum" else "a project assumption"
    return f"The area is {colour}. {names[first.id]} is the shortest bridge shown, at {lead} ({kind}). {grid_bit}"


def timeline(options: list[SizedOption]) -> list[TimelineRow]:
    return [
        TimelineRow(
            id=option.id,
            label=option.name,
            months=option.lead_months,
            open_ended=option.lead_open_ended,
            basis=option.lead_basis,
        )
        for option in options
    ]


def _grid_option(
    *,
    snapshot: date,
    relief_year: int | None,
    supply_label: str | None,
    operator: str,
) -> SizedOption:
    enexis = "enexis" in operator.lower()
    signal = ""
    if enexis:
        signal = (
            " Enexis writes, about its waiting list and not about this postcode: "
            f"“{ENEXIS_WAIT_SENTENCE}” That sentence is not used as the lead time."
        )
    if relief_year is None:
        where = supply_label or "this postcode"
        return SizedOption(
            id="grid_wait",
            name="Wait for the grid",
            summary="No bridge hardware. The lead time is whatever the snapshot publishes.",
            components=[],
            lead_months=None,
            lead_open_ended=False,
            lead_basis="not_published",
            lead_note=(
                f"No relief_year is published for {where}."
                + signal
            ),
            source_ids=["netcongestie", "enexis_wachtlijst"] if enexis else ["netcongestie"],
        )
    months = months_until_january(snapshot, relief_year)
    label = supply_label or "the matched supply area"
    return SizedOption(
        id="grid_wait",
        name="Wait for the grid",
        summary=(
            f"Published year {relief_year} on {label}. "
            f"{months} whole months from {snapshot.isoformat()} to 1 January {relief_year}."
        ),
        components=[],
        lead_months=float(months),
        lead_open_ended=False,
        lead_basis="published_year",
        lead_note=(
            f"relief_year is {relief_year}. The file does not publish a month, "
            f"so the bar counts whole months from the snapshot month to January of that year. "
            f"From {snapshot.isoformat()} that is {months} months."
            + signal
        ),
        source_ids=["netcongestie", "enexis_wachtlijst"] if enexis else ["netcongestie"],
    )


def _contract(*, option_id: str, name: str, unserved: float, detail: str) -> SizedOption:
    return SizedOption(
        id=option_id,
        name=name,
        summary=(
            f"The unserved peak to discuss is {unserved:g} kW. No kWh, because this is not hardware."
        ),
        components=[
            Component(
                name="Capacity to discuss",
                kw=unserved,
                note="Equal to the unserved peak under the current fraction. Not an offer.",
            )
        ],
        lead_months=None,
        lead_open_ended=False,
        lead_basis="not_published",
        lead_note=detail,
        source_ids=["netcongestie"],
    )
