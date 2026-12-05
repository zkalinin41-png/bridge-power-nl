"""Schema validation for the pinned v1.0.0 client."""

from bridge_power.congestion import open_catalog
from bridge_power.netcongestie import SchemaError, parse_area, parse_bundle


def test_fixture_matches_v1() -> None:
    catalog = open_catalog(demo=True)
    bundle = catalog.bundle
    assert bundle.api_version == "1.0.0"
    assert bundle.live is False
    assert bundle.index.api_version == "1.0.0"
    assert bundle.meta.api_version == "1.0.0"
    assert bundle.meta.snapshot_date == "2026-12-04"
    assert bundle.areas
    assert bundle.areas[0].api_version == "1.0.0"


def test_bundle_rejects_other_versions() -> None:
    payload = open_catalog(demo=True).bundle.model_dump(mode="json")
    payload["index"]["api_version"] = "0.9.0"
    try:
        parse_bundle(payload)
    except SchemaError as exc:
        assert "api_version" in str(exc)
    else:
        raise AssertionError("expected SchemaError")


def test_area_requires_operator_and_directions() -> None:
    try:
        parse_area({"api_version": "1.0.0", "id": "pc4:1015:Liander"})
    except SchemaError as exc:
        assert "operator" in str(exc)
    else:
        raise AssertionError("expected SchemaError")
