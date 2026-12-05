"""Spec sheet rendered from tool outputs.

The sheet is indicative sales material. It is not produced by the model, so a
model note cannot change a kilowatt.
"""

from __future__ import annotations

from pathlib import Path

from fpdf import FPDF

from bridge_power.models import ConfigureResponse
from bridge_power.sources import (
    ATTRIBUTION_GRID,
    ENEXIS_WAIT_SENTENCE,
    WKK_LEAD_SENTENCE,
    WKK_SCOPE_SENTENCE,
)

FONTS = (
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/dejavu/DejaVuSans.ttf"),
)
FONTS_BOLD = (
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    Path("/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
)


def explanation(result: ConfigureResponse) -> str:
    if result.location is None or result.congestion is None or result.load is None:
        return result.boundary.refusal or "No result."
    area = result.congestion.primary
    counts = ", ".join(f"{key}: {count}" for key, count in sorted(area.status_counts.items()))
    lines = [
        "Indicative only. This is not engineering advice and not a grid-capacity confirmation.",
        (
            f"{result.location.label} resolves to postcode {result.location.pc4} "
            f"({area.municipality or 'municipality not on the row'}, {area.operator}). "
            f"Resolver: {result.location.resolver}."
        ),
        (
            f"Offtake colour {area.status} ({area.status_label_nl}), the highest PC6 code "
            f"in the snapshot. PC6 mix: {counts or 'not published'}. {result.congestion.relief_note} "
            f"{result.congestion.queue_note}"
        ),
        _load_sentence(result),
    ]
    for option in result.options:
        lead = _lead_phrase(option.lead_months, option.lead_open_ended, option.lead_basis)
        lines.append(f"{option.name}: {option.summary} Lead: {lead}. {option.lead_note}")
    lines.append(
        "Signals that are not this site's grid lead time. "
        f"Enexis waiting-list page: “{ENEXIS_WAIT_SENTENCE}” "
        "The page also says list position follows the ACM priority framework and then the "
        "time the request or the signed offer was completed, and that a customer without a "
        "signed offer is on an interest list. "
        f"WKK barometer, greenhouse gas-engine CHP: “{WKK_LEAD_SENTENCE}” {WKK_SCOPE_SENTENCE}"
    )
    lines.append(
        "Bridge Power can draft this indicative comparison. It cannot give a binding "
        "capacity answer, detailed engineering, a permit, an emissions figure, or a price."
    )
    for figure in result.congestion.figures:
        shown = figure.value if figure.value is not None else "not published"
        lines.append(
            f"Provenance {figure.field} = {shown}. Dataset {figure.dataset}, "
            f"operator {figure.operator}, snapshot {figure.snapshot_at}, "
            f"licence {figure.licence}. Record {figure.record_url}. Map {figure.map_url}."
        )
    lines.append(ATTRIBUTION_GRID)
    return "\n\n".join(lines)


def to_markdown(result: ConfigureResponse) -> str:
    body = explanation(result)
    source_lines = [
        f"- [{source.title}]({source.url}). {source.licence}"
        + (f" Licence: {source.licence_url}." if source.licence_url else "")
        for source in result.sources
    ]
    assumption_lines = [
        f"- {item.label}: {item.value:g} {item.unit} ({item.basis.replace('_', ' ')}). {item.detail}"
        for item in result.assumptions
    ]
    trace_lines = [f"- {step.index}. {step.summary}" for step in result.trace]
    parts = [
        "# Bridge Power spec sheet",
        "",
        "**Indicative.** Not engineering advice. Not a binding grid-capacity answer.",
        "",
        body,
        "",
        "## Assumptions",
        "",
        *assumption_lines,
        "",
        "## Sources",
        "",
        *source_lines,
        "",
        "## Trace",
        "",
        *trace_lines,
        "",
    ]
    if result.model_note:
        parts.extend(["## Model note", "", result.model_note, ""])
    if result.warnings:
        parts.extend(["## Warnings", "", *[f"- {warning}" for warning in result.warnings], ""])
    return "\n".join(parts)


def to_pdf(result: ConfigureResponse) -> bytes:
    regular = _font(FONTS)
    bold = _font(FONTS_BOLD)
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_margins(15, 15, 15)
    pdf.add_font("DejaVu", "", str(regular))
    pdf.add_font("DejaVu", "B", str(bold))
    pdf.add_page()
    pdf.set_font("DejaVu", "B", 14)
    pdf.multi_cell(0, 7, "Bridge Power spec sheet")
    pdf.set_font("DejaVu", "", 9)
    pdf.multi_cell(
        0,
        5,
        "Indicative. Not engineering advice. Not a binding grid-capacity answer.",
    )
    pdf.ln(2)
    pdf.set_font("DejaVu", "", 9)
    pdf.multi_cell(0, 4.6, to_markdown(result))
    return bytes(pdf.output())


def _load_sentence(result: ConfigureResponse) -> str:
    load = result.load
    assert load is not None
    annual = f"{load.annual_kwh:g} kWh" if load.annual_kwh is not None else "not provided"
    hours = (
        f"{load.equivalent_full_load_hours:g} h"
        if load.equivalent_full_load_hours is not None
        else "not provided"
    )
    return (
        f"Load from {load.source}: peak {load.peak_kw:g} kW, energy {annual}, "
        f"equivalent full-load hours {hours}."
    )


def _lead_phrase(months: float | None, open_ended: bool, basis: str) -> str:
    if months is None:
        return "not published"
    prefix = "more than " if open_ended else ""
    return f"{prefix}{months:g} months ({basis.replace('_', ' ')})"


def _font(paths: tuple[Path, ...]) -> Path:
    for path in paths:
        if path.is_file():
            return path
    raise FileNotFoundError("DejaVu Sans is not installed. Install fonts-dejavu-core.")
