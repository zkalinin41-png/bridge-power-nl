"""Schema validation and provenance for the pinned v1 client."""

from pydantic import ValidationError

from bridge_power.congestion import open_catalog
from bridge_power.netcongestie import SchemaError, parse_bundle, parse_record


def test_fixture_bundle_validates() -> None:
    catalog = open_catalog(demo=True)
    assert catalog.bundle.api_version == "v1"
    assert catalog.bundle.live is False
    assert catalog.bundle.meta.schema_version == 1
    assert catalog.bundle.meta.dataset == "netcongestie-nl"


def test_record_schema_rejects_missing_operator() -> None:
    try:
        parse_record({"id": "x", "area_type": "postcode4", "area_id": "1015"})
    except SchemaError as exc:
        assert "operator" in str(exc)
    else:
        raise AssertionError("expected SchemaError")


def test_bundle_schema_rejects_unknown_version() -> None:
    catalog = open_catalog(demo=True)
    payload = catalog.bundle.model_dump(mode="json")
    payload["meta"]["schema_version"] = 9
    try:
        parse_bundle(payload)
    except SchemaError as exc:
        assert "schema_version" in str(exc)
    else:
        raise AssertionError("expected SchemaError")


def test_validation_error_is_wrapped() -> None:
    try:
        parse_record({"id": 1})
    except SchemaError:
        return
    raise AssertionError("expected SchemaError")


def test_direct_model_still_rejects() -> None:
    from bridge_power.netcongestie import ApiRecord

    try:
        ApiRecord.model_validate({"id": "only"})
    except ValidationError:
        return
    raise AssertionError("expected ValidationError")
