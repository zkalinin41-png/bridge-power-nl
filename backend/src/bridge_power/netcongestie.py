"""Typed client for the netcongestie-nl v1 JSON API.

The client does not import that project. It validates the record shape
documented with the 2026-12-04 snapshot. v1 was not published on 2026-12-05
(docs/api.md missing, /api/v1/ 404), so demo mode reads the fixture only.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

API_VERSION = "v1"
API_BASE = "https://zkalinin41-png.github.io/netcongestie-nl/api/v1"
MAP_SITE = "https://zkalinin41-png.github.io/netcongestie-nl/"
CHECKED_ON = "2026-12-05"
FIXTURE = Path(__file__).resolve().parent / "data" / "fixtures" / "netcongestie_v1.json"

DataMode = Literal["fixture", "live"]


class SchemaError(ValueError):
    """The payload is not the pinned v1 record schema."""


class ApiSource(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    title: str
    source_url: str
    license: str
    license_url: str
    attribution: str
    retrieved_at: str
    description: str = ""


class ApiMeta(BaseModel):
    model_config = ConfigDict(extra="ignore")

    schema_version: int
    dataset: str
    retrieved_at: str
    content_hash: str
    indicative: bool
    attribution: str
    sources: list[ApiSource]


class ApiRecord(BaseModel):
    """One area row as documented by netcongestie-nl."""

    model_config = ConfigDict(extra="ignore")

    id: str
    area_type: Literal["postcode4", "supply_area"]
    area_id: str
    operator: str
    direction: Literal["offtake", "feed_in"]
    direction_nl: str
    source: str
    retrieved_at: str
    source_url: str
    license: str
    license_url: str
    area_name: str | None = None
    status_code: int | None = None
    status: str | None = None
    status_label_nl: str | None = None
    pc6_count: int | None = None
    status_counts: dict[str, int] | None = None
    municipality: str | None = None
    province: str | None = None
    lat: float | None = None
    lon: float | None = None
    queue_mw: float | None = None
    queue_requests: float | None = None
    capacity_mw: float | None = None
    required_mw: float | None = None
    expected_year_resolved: int | None = None
    detail_url: str | None = None
    geometry_license: str | None = None


class ApiHistory(BaseModel):
    model_config = ConfigDict(extra="ignore")

    since: str
    month: str
    month_changes: list[dict[str, object]] = Field(default_factory=list)
    note: str | None = None


class ApiAlerts(BaseModel):
    model_config = ConfigDict(extra="ignore")

    version: str
    title: str
    items: list[dict[str, object]] = Field(default_factory=list)


class ApiBundle(BaseModel):
    api_version: Literal["v1"]
    base_url: str
    live: bool
    checked_on: str
    note: str
    meta: ApiMeta
    history: ApiHistory
    alerts: ApiAlerts
    records: list[ApiRecord]


def parse_bundle(payload: object) -> ApiBundle:
    try:
        bundle = ApiBundle.model_validate(payload)
    except ValidationError as exc:
        raise SchemaError(str(exc)) from exc
    if bundle.meta.schema_version != 1:
        raise SchemaError(f"Unsupported schema_version {bundle.meta.schema_version}")
    return bundle


def parse_record(payload: object) -> ApiRecord:
    try:
        return ApiRecord.model_validate(payload)
    except ValidationError as exc:
        raise SchemaError(str(exc)) from exc


def record_url(record_id: str, base: str = API_BASE) -> str:
    return f"{base}/records/{record_id}.json"


def map_url(pc4: str) -> str:
    return f"{MAP_SITE}?q={pc4}"


class NetcongestieClient:
    def __init__(self, *, demo: bool, base_url: str = API_BASE) -> None:
        self.demo = demo
        self.base_url = base_url.rstrip("/")

    def load(self) -> ApiBundle:
        if self.demo:
            return self._fixture()
        try:
            return self._live()
        except (httpx.HTTPError, SchemaError, OSError):
            bundle = self._fixture()
            return bundle.model_copy(
                update={
                    "live": False,
                    "note": (
                        "v1 did not return a valid bundle. Using the offline fixture. "
                        + bundle.note
                    ),
                }
            )

    def _fixture(self) -> ApiBundle:
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        return parse_bundle(payload)

    def _live(self) -> ApiBundle:
        meta = self._get("meta.json")
        history = self._get("history.json")
        alerts = self._get("alerts.json")
        records = self._get("records.json")
        return parse_bundle(
            {
                "api_version": API_VERSION,
                "base_url": self.base_url,
                "live": True,
                "checked_on": CHECKED_ON,
                "note": "Loaded from the pinned v1 API.",
                "meta": meta,
                "history": history,
                "alerts": alerts,
                "records": records["records"] if isinstance(records, dict) else records,
            }
        )

    def _get(self, name: str) -> object:
        response = httpx.get(f"{self.base_url}/{name}", timeout=20)
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, (dict, list)):
            raise SchemaError(f"{name} is not a JSON object or list")
        return body
