"""Turn a peak, an annual total, hours, or an hourly CSV into one load profile.

The CSV wins when it is present. Rows are treated as one hour unless a `hours`
column says otherwise, and that choice is returned as a warning.
"""

from __future__ import annotations

import csv
import io

from bridge_power.models import LoadProfile

MAX_ROWS = 20_000
POWER_COLUMNS = ("kw", "power", "vermogen", "kw_avg")
ENERGY_COLUMNS = ("kwh", "energy", "energie")


class LoadError(ValueError):
    pass


def normalize(
    *,
    peak_kw: float | None,
    annual_kwh: float | None,
    operating_hours: float | None,
    csv_text: str | None,
) -> LoadProfile:
    if csv_text and csv_text.strip():
        profile = _from_csv(csv_text)
        if any(value is not None for value in (peak_kw, annual_kwh, operating_hours)):
            profile.warnings.append(
                "Peak, annual kWh, and hours on the form were ignored because a CSV was uploaded."
            )
        return profile
    if peak_kw is None:
        raise LoadError("Enter a peak kW, or upload a CSV with a kW or kWh column.")
    warnings: list[str] = []
    if annual_kwh is not None and operating_hours is not None and peak_kw > 0:
        implied = peak_kw * operating_hours
        if annual_kwh > 0 and abs(implied - annual_kwh) / annual_kwh > 0.05:
            warnings.append(
                "Peak times hours differs from annual kWh by more than 5 percent. "
                "Annual kWh is kept and hours are recomputed from peak and annual energy."
            )
            hours = annual_kwh / peak_kw
            return LoadProfile(
                peak_kw=peak_kw,
                annual_kwh=annual_kwh,
                equivalent_full_load_hours=hours,
                source="peak_and_annual",
                warnings=warnings,
            )
    if annual_kwh is not None:
        hours = annual_kwh / peak_kw if peak_kw else None
        return LoadProfile(
            peak_kw=peak_kw,
            annual_kwh=annual_kwh,
            equivalent_full_load_hours=hours,
            source="peak_and_annual",
            warnings=warnings,
        )
    if operating_hours is not None:
        return LoadProfile(
            peak_kw=peak_kw,
            annual_kwh=peak_kw * operating_hours,
            equivalent_full_load_hours=operating_hours,
            source="peak_and_hours",
            warnings=warnings,
        )
    warnings.append("Annual energy was not provided. Sizing uses the peak only.")
    return LoadProfile(peak_kw=peak_kw, source="peak_only", warnings=warnings)


def _from_csv(text: str) -> LoadProfile:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise LoadError("The CSV needs a header row.")
    fields = {name.strip().casefold(): name for name in reader.fieldnames if name}
    power_key = _first(fields, POWER_COLUMNS)
    energy_key = _first(fields, ENERGY_COLUMNS)
    hours_key = _first(fields, ("hours", "dt", "duur"))
    if power_key is None and energy_key is None:
        raise LoadError("The CSV needs a kW or kWh column.")
    powers: list[float] = []
    energies: list[float] = []
    intervals: list[float] = []
    for index, row in enumerate(reader):
        if index >= MAX_ROWS:
            raise LoadError(f"The CSV has more than {MAX_ROWS} rows.")
        if power_key is not None:
            powers.append(_cell(row.get(fields[power_key]), power_key))
        if energy_key is not None:
            energies.append(_cell(row.get(fields[energy_key]), energy_key))
        if hours_key is not None:
            intervals.append(_cell(row.get(fields[hours_key]), hours_key))
    if not powers and not energies:
        raise LoadError("The CSV has no data rows.")
    warnings: list[str] = []
    if intervals:
        interval = sum(intervals) / len(intervals)
        if any(abs(item - interval) > 1e-6 for item in intervals):
            warnings.append("Interval lengths differ. Energy uses each row's own hours.")
    else:
        interval = 1.0
        intervals = [1.0] * max(len(powers), len(energies))
        warnings.append("No hours column. Each row is treated as one hour.")
    if powers:
        peak = max(powers)
        annual = sum(power * step for power, step in zip(powers, intervals, strict=False))
    else:
        annual = sum(energies)
        peak = max(
            (energy / step if step else 0.0) for energy, step in zip(energies, intervals, strict=False)
        )
    if peak <= 0:
        raise LoadError("The CSV peak must be above zero.")
    hours = annual / peak if peak else None
    return LoadProfile(
        peak_kw=peak,
        annual_kwh=annual,
        equivalent_full_load_hours=hours,
        source="csv",
        interval_hours=interval,
        rows=max(len(powers), len(energies)),
        warnings=warnings,
    )


def _first(fields: dict[str, str], names: tuple[str, ...]) -> str | None:
    for name in names:
        if name in fields:
            return name
    return None


def _cell(raw: str | None, column: str) -> float:
    if raw is None or raw.strip() == "":
        raise LoadError(f"Empty value in column {column}.")
    try:
        return float(raw.strip().replace(",", "."))
    except ValueError as exc:
        raise LoadError(f"Column {column} has a non-numeric value {raw!r}.") from exc
