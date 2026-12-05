"""Deterministic sizing. These figures must not depend on a model."""

from datetime import date

from bridge_power.assumptions import apply_overrides, catalog
from bridge_power.models import LoadProfile
from bridge_power.sizing import months_until_january, round1, size_options

SNAPSHOT = date(2026, 12, 4)


def _load() -> LoadProfile:
    return LoadProfile(
        peak_kw=400,
        annual_kwh=1_200_000,
        equivalent_full_load_hours=3000,
        source="peak_and_annual",
    )


def test_months_to_january_2029() -> None:
    assert months_until_january(SNAPSHOT, 2029) == 25
    assert months_until_january(SNAPSHOT, 2026) == 0


def test_round1_half_up() -> None:
    assert round1(222.222222) == 222.2
    assert round1(177.777777) == 177.8


def test_golden_red_peak() -> None:
    options = size_options(
        _load(),
        status="red",
        fraction=1.0,
        assumptions=catalog(),
        snapshot=SNAPSHOT,
        relief_year=2029,
        supply_label="OS WESTZAANSTRAAT 10-1i",
        operator="Liander",
    )
    by_id = {option.id: option for option in options}
    assert by_id["grid_wait"].lead_months == 25
    assert by_id["grid_wait"].lead_basis == "published_year"
    battery = {item.name: item for item in by_id["bess_genset"].components}
    assert battery["Genset"].kw == 400
    assert battery["Battery, usable"].kw == 100
    assert battery["Battery, usable"].kwh == 200
    assert battery["Battery, nameplate"].kwh == 222.2
    assert by_id["bess_genset"].lead_months == 12
    assert by_id["bess_genset"].lead_basis == "project_assumption"
    hybrid = {item.name: item for item in by_id["wkk_hybrid"].components}
    assert hybrid["WKK, electric"].kw == 240
    assert hybrid["WKK, thermal"].kw == 240
    assert hybrid["Hybrid battery, nameplate"].kwh == 177.8
    assert by_id["wkk_hybrid"].lead_months == 36
    assert by_id["wkk_hybrid"].lead_open_ended is True
    assert by_id["blokstroom"].lead_months is None
    assert by_id["cbc"].lead_basis == "not_published"
    assert "10 jaar" not in (by_id["grid_wait"].lead_note)


def test_duration_override_changes_nameplate() -> None:
    assumptions, _notes = apply_overrides({"bess_duration_h": 4})
    options = size_options(
        _load(),
        status="red",
        fraction=1.0,
        assumptions=assumptions,
        snapshot=SNAPSHOT,
        relief_year=None,
        supply_label=None,
        operator="Liander",
    )
    battery = {item.name: item for item in options[1].components}
    assert battery["Battery, usable"].kwh == 400
    assert battery["Battery, nameplate"].kwh == 444.4
