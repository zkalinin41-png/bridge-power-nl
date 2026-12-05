"""Client for netcongestie-nl API v1.0.0.

Pinned to git tag v1.0.0 and https://zkalinin41-png.github.io/netcongestie-nl/api/v1/schema.json.
This module does not import that project. Demo and tests read the fixture.
Normal mode fetches the live files and does not fall back to the fixture.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

API_VERSION = "1.0.0"
API_BASE = "https://zkalinin41-png.github.io/netcongestie-nl/api/v1"
SCHEMA_URL = f"{API_BASE}/schema.json"
DOCS_URL = "https://github.com/zkalinin41-png/netcongestie-nl/blob/v1.0.0/docs/api.md"
FIXTURE = Path(__file__).resolve().parent / "data" / "fixtures" / "netcongestie_v1.json"

JsonScalar = str | int | float | bool | None


class SchemaError(ValueError):
    """The payload is not API v1.0.0."""


class ApiSource(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    title: str | None = None
    source_url: str | None = None
    license: str
    license_url: str | None = None
    attribution: str


class ApiIndex(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_version: Literal["1.0.0"]
    title: str | None = None
    snapshot_date: str | None
    retrieved_at: str | None
    base_url: str
    area_count: int
    deep_link: str
    endpoints: dict[str, str]


class ApiMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_version: Literal["1.0.0"]
    snapshot_date: str | None
    retrieved_at: str | None
    content_hash: str | None = None
    demo: bool = False
    operators: list[str]
    attribution: str | None
    sources: list[ApiSource]


class Direction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str | None
    status_code: int | None
    status_label_nl: str | None = None
    queue_mw: float | None
    queue_requests: float | None
    relief_year: int | None
    capacity_mw: float | None


class HistoryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retrieved_at: str | None
    direction: str | None
    before_status: JsonScalar = None
    after_status: JsonScalar = None
    before_code: JsonScalar = None
    after_code: JsonScalar = None


class ApiArea(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_version: Literal["1.0.0"]
    id: str
    slug: str
    url: str
    map_url: str
    area_type: Literal["postcode4", "supply_area"]
    area_id: str
    area_name: str | None = None
    operator: str
    municipality: str | None = None
    province: str | None = None
    lat: float | None = None
    lon: float | None = None
    supply_area_id: str | None = None
    year: int | None = None
    retrieved_at: str | None
    offtake: Direction | None
    feed_in: Direction | None
    history: list[HistoryItem]
    license: str | None
    license_url: str | None = None
    attribution: str | None
    source_url: str | None


class PostcodeRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    slug: str
    operator: str
    url: str


class ApiPostcodes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_version: Literal["1.0.0"]
    postcodes: dict[str, list[PostcodeRef]]


class ApiChange(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    direction: Literal["offtake", "feed_in"]
    map_url: str
    before_status: JsonScalar = None
    after_status: JsonScalar = None
    url: str | None = None
    slug: str | None = None


class ApiChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_version: Literal["1.0.0"]
    since: str | None = None
    month: str | None = None
    note: str | None = None
    truncated: bool
    changes: list[ApiChange]


class ApiBundle(BaseModel):
    """Demo fixture: index files plus the area records those tests need."""

    api_version: Literal["1.0.0"]
    live: bool
    note: str
    index: ApiIndex
    meta: ApiMeta
    postcodes: ApiPostcodes
    changes: ApiChanges
    areas: list[ApiArea] = Field(default_factory=list)


def parse_bundle(payload: object) -> ApiBundle:
    try:
        bundle = ApiBundle.model_validate(payload)
    except ValidationError as exc:
        raise SchemaError(str(exc)) from exc
    return bundle


def parse_area(payload: object) -> ApiArea:
    try:
        return ApiArea.model_validate(payload)
    except ValidationError as exc:
        raise SchemaError(str(exc)) from exc


class NetcongestieClient:
    def __init__(self, *, demo: bool, base_url: str = API_BASE) -> None:
        self.demo = demo
        self.base_url = base_url.rstrip("/")
        self._areas: dict[str, ApiArea] = {}

    def load(self) -> ApiBundle:
        if self.demo:
            bundle = self._read_fixture()
            for area in bundle.areas:
                self._areas[area.url] = area
            return bundle
        index = self._model(ApiIndex, self._get("index.json"))
        meta = self._model(ApiMeta, self._get("meta.json"))
        postcodes = self._model(ApiPostcodes, self._get("postcodes.json"))
        changes = self._model(ApiChanges, self._get("changes.json"))
        return ApiBundle(
            api_version=API_VERSION,
            live=True,
            note="Loaded from netcongestie-nl API v1.0.0.",
            index=index,
            meta=meta,
            postcodes=postcodes,
            changes=changes,
            areas=[],
        )

    def area(self, url: str) -> ApiArea:
        cached = self._areas.get(url)
        if cached is not None:
            return cached
        if self.demo:
            raise SchemaError(f"Fixture has no area {url}")
        loaded = parse_area(self._get_url(url))
        self._areas[url] = loaded
        return loaded

    def _read_fixture(self) -> ApiBundle:
        return parse_bundle(json.loads(FIXTURE.read_text(encoding="utf-8")))

    def _get(self, name: str) -> object:
        return self._get_url(f"{self.base_url}/{name}")

    def _get_url(self, url: str) -> object:
        try:
            response = httpx.get(url, timeout=30)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise SchemaError(f"GET {url} failed: {exc}") from exc
        body = response.json()
        if not isinstance(body, dict):
            raise SchemaError(f"{url} is not a JSON object")
        return body

    def _model[T: BaseModel](self, kind: type[T], payload: object) -> T:
        try:
            return kind.model_validate(payload)
        except ValidationError as exc:
            raise SchemaError(str(exc)) from exc
