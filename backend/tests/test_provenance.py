"""Every congestion number carries dataset, operator, snapshot, licence, and links."""

from bridge_power.congestion import open_catalog

FIELDS = ("status", "queue_mw", "relief_year", "capacity_mw")
RECORD = "https://zkalinin41-png.github.io/netcongestie-nl/api/v1/areas/pc4-1015-liander.json"
MAP = "https://zkalinin41-png.github.io/netcongestie-nl/#area=pc4%3A1015%3ALiander"


def test_1015_figures_are_sourced() -> None:
    view = open_catalog(demo=True).view("1015")
    figures = {figure.field: figure for figure in view.figures}
    assert set(FIELDS) <= set(figures)
    status = figures["status"]
    assert status.value == "red"
    assert status.dataset == "netcongestie-nl"
    assert status.operator == "Liander"
    assert status.snapshot_at is not None and status.snapshot_at.startswith("2026-12-04")
    assert "gebruiksvoorwaarden" in status.licence
    assert status.licence_url is not None
    assert status.record_url == RECORD
    assert status.map_url == MAP
    assert figures["relief_year"].value == "2029"
    assert figures["queue_mw"].value == "15.22672"
    assert figures["capacity_mw"].value == "68"
    for field in FIELDS:
        assert figures[field].record_url == RECORD
        assert figures[field].map_url == MAP


def test_missing_year_is_still_attributed() -> None:
    view = open_catalog(demo=True).view("1012")
    year = next(figure for figure in view.figures if figure.field == "relief_year")
    assert year.value is None
    assert year.operator == "Liander"
    assert year.snapshot_at is not None and year.snapshot_at.startswith("2026-12-04")
    assert "pc4-1012-liander" in year.record_url
    assert year.map_url.endswith("pc4%3A1012%3ALiander")


def test_sources_panel_orders_the_flow() -> None:
    flow = open_catalog(demo=True).flow()
    ids = [stage.id for stage in flow.stages]
    assert ids[-2] == "netcongestie"
    assert ids[-1] == "agent"
    net = flow.stages[-2]
    assert net.status == "fixture"
    assert net.refreshed_at is not None and net.refreshed_at.startswith("2026-12-04")
    assert "v1.0.0" in net.name
