"""Every congestion number carries dataset, operator, snapshot, licence, and links."""

from bridge_power.congestion import open_catalog

FIELDS = ("status", "queue_mw", "expected_year_resolved", "capacity_mw")


def test_1015_figures_are_sourced() -> None:
    view = open_catalog(demo=True).view("1015")
    figures = {figure.field: figure for figure in view.figures}
    assert set(FIELDS) <= set(figures)
    status = figures["status"]
    assert status.value == "red"
    assert status.dataset == "netcongestie-nl"
    assert status.operator == "Liander"
    assert status.snapshot_at.startswith("2026-12-04")
    assert "gebruiksvoorwaarden" in status.licence
    assert status.licence_url is not None
    assert status.record_url == (
        "https://zkalinin41-png.github.io/netcongestie-nl/api/v1/records/"
        "pc4:1015:Liander:offtake.json"
    )
    assert status.map_url == "https://zkalinin41-png.github.io/netcongestie-nl/?q=1015"
    assert figures["expected_year_resolved"].value == "2029"
    assert figures["queue_mw"].value == "15.22672"
    assert figures["capacity_mw"].value == "68"
    for field in ("queue_mw", "expected_year_resolved", "capacity_mw"):
        assert figures[field].record_id.startswith("supply:")
        assert figures[field].record_url.endswith(".json")
        assert "api/v1/records/" in figures[field].record_url


def test_missing_year_is_still_attributed() -> None:
    view = open_catalog(demo=True).view("1012")
    year = next(figure for figure in view.figures if figure.field == "expected_year_resolved")
    assert year.value is None
    assert year.operator == "Liander"
    assert year.snapshot_at.startswith("2026-12-04")
    assert year.map_url.endswith("?q=1012")


def test_sources_panel_orders_the_flow() -> None:
    flow = open_catalog(demo=True).flow()
    ids = [stage.id for stage in flow.stages]
    assert ids[-2] == "netcongestie"
    assert ids[-1] == "agent"
    net = flow.stages[-2]
    assert net.status == "fixture"
    assert net.refreshed_at is not None and net.refreshed_at.startswith("2026-12-04")
    assert flow.stages[0].refreshed_at is not None
