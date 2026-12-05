"""Shared request and response models.

Numbers in a response come from the sizing module. The model note is prose and
is allowed to be absent.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from bridge_power.sources import Citation

Side = Literal["can", "mixed", "refused"]
LeadBasis = Literal["published_year", "project_assumption", "cited_minimum", "not_published"]
AssumptionBasis = Literal["project_assumption", "cited"]
Resolver = Literal["snapshot_postcode", "pdok_fixture", "pdok_live"]
LoadSource = Literal["csv", "peak_and_annual", "peak_and_hours", "peak_only"]
TraceKind = Literal["guardrail", "tool", "draft", "assembly"]


class Boundary(BaseModel):
    indicative: Literal[True] = True
    side: Side
    can: list[str]
    cannot: list[str]
    refused: list[str] = Field(default_factory=list)
    refusal: str | None = None


class Assumption(BaseModel):
    id: str
    label: str
    value: float
    unit: str
    minimum: float
    maximum: float
    basis: AssumptionBasis
    source_id: str | None = None
    detail: str
    overridden: bool = False


class Location(BaseModel):
    query: str
    label: str
    pc4: str
    postcode: str | None = None
    municipality: str | None = None
    province: str | None = None
    lat: float | None = None
    lon: float | None = None
    resolver: Resolver
    source_id: str


class Figure(BaseModel):
    """Provenance for one number taken from netcongestie-nl."""

    field: str
    value: str | None
    dataset: str
    operator: str
    snapshot_at: str
    licence: str
    licence_url: str | None = None
    record_id: str
    record_url: str
    map_url: str


class AreaRecord(BaseModel):
    pc4: str
    operator: str
    status: str | None = None
    status_code: int | None = None
    status_label_nl: str | None = None
    area_name: str | None = None
    municipality: str | None = None
    province: str | None = None
    lat: float | None = None
    lon: float | None = None
    pc6_count: int | None = None
    status_counts: dict[str, int] = Field(default_factory=dict)
    supply_matched: bool = False
    supply_id: str | None = None
    queue_mw: float | None = None
    queue_requests: float | None = None
    capacity_mw: float | None = None
    required_mw: float | None = None
    relief_year: int | None = None
    supply_detail_url: str | None = None
    record_id: str | None = None
    record_url: str | None = None
    map_url: str | None = None
    licence: str | None = None
    licence_url: str | None = None
    snapshot_at: str | None = None


class CongestionView(BaseModel):
    primary: AreaRecord
    others: list[AreaRecord]
    snapshot_date: str
    retrieved_at: str
    content_hash: str
    mixed_colours: bool
    relief_note: str
    queue_note: str
    join_note: str
    figures: list[Figure] = Field(default_factory=list)
    data_mode: Literal["fixture", "live"] = "fixture"


class LoadProfile(BaseModel):
    peak_kw: float
    annual_kwh: float | None = None
    equivalent_full_load_hours: float | None = None
    source: LoadSource
    interval_hours: float | None = None
    rows: int | None = None
    warnings: list[str] = Field(default_factory=list)


class Component(BaseModel):
    name: str
    kw: float | None = None
    kwh: float | None = None
    note: str


class SizedOption(BaseModel):
    id: str
    name: str
    badge: Literal["Indicative"] = "Indicative"
    summary: str
    components: list[Component]
    lead_months: float | None
    lead_open_ended: bool
    lead_basis: LeadBasis
    lead_note: str
    source_ids: list[str]


class TimelineRow(BaseModel):
    id: str
    label: str
    months: float | None
    open_ended: bool
    basis: LeadBasis


class TraceStep(BaseModel):
    index: int
    kind: TraceKind
    summary: str
    tool: str | None = None
    inputs: dict[str, object] = Field(default_factory=dict)
    outputs: dict[str, object] = Field(default_factory=dict)
    sources: list[Citation] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


class ConfigureRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    peak_kw: float | None = Field(default=None, gt=0, le=1_000_000)
    annual_kwh: float | None = Field(default=None, ge=0, le=50_000_000_000)
    operating_hours: float | None = Field(default=None, ge=0, le=8760 * 2)
    csv_text: str | None = Field(default=None, max_length=1_500_000)
    note: str = Field(default="", max_length=2_000)
    assumptions: dict[str, float] = Field(default_factory=dict)
    operator: str | None = Field(default=None, max_length=80)


class ConfigureResponse(BaseModel):
    run_id: str
    demo: bool
    model: str
    indicative: Literal[True] = True
    badge: Literal["Indicative"] = "Indicative"
    boundary: Boundary
    location: Location | None = None
    congestion: CongestionView | None = None
    load: LoadProfile | None = None
    options: list[SizedOption] = Field(default_factory=list)
    timeline: list[TimelineRow] = Field(default_factory=list)
    assumptions: list[Assumption] = Field(default_factory=list)
    sources: list[Citation] = Field(default_factory=list)
    headline: str = ""
    explanation: str
    model_note: str | None = None
    model_note_status: Literal["recorded", "accepted", "replaced", "none"]
    spec_markdown: str
    warnings: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)
    attribution: str


class AskRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2_000)


class AskResponse(BaseModel):
    indicative: Literal[True] = True
    boundary: Boundary
    redirect: str


class Notice(BaseModel):
    id: str
    title: str
    date: str
    abstract: str | None = None
    creator: str
    type: str
    url: str


class Fact(BaseModel):
    text: str
    source_id: str
    url: str


class Dossier(BaseModel):
    pc4: str
    operator: str
    municipality: str | None
    province: str | None
    indicative: Literal[True] = True
    badge: Literal["Indicative"] = "Indicative"
    area: AreaRecord
    facts: list[Fact]
    notices: list[Notice]
    applicant: None = None
    applicant_note: str
    boundary: Boundary
    sources: list[Citation]
    notice_note: str


class AreaHit(BaseModel):
    pc4: str
    operator: str
    municipality: str | None
    province: str | None
    status: str | None
    area_name: str | None
    relief_year: int | None
    queue_mw: float | None


class RadarPage(BaseModel):
    total: int
    hits: list[AreaHit]
    indicative: Literal[True] = True
    badge: Literal["Indicative"] = "Indicative"


class MapPoint(BaseModel):
    pc4: str
    operator: str
    status: str | None
    municipality: str | None
    lat: float | None
    lon: float | None
    record_url: str
    map_url: str


class GridIndex(BaseModel):
    indicative: Literal[True] = True
    badge: Literal["Indicative"] = "Indicative"
    mode: Literal["fixture", "live"]
    api_base: str
    retrieved_at: str
    content_hash: str
    checked_on: str
    note: str
    history_note: str
    recent_changes: list[str]
    points: list[MapPoint]


class SourceStage(BaseModel):
    id: str
    name: str
    status: str
    refreshed_at: str | None
    detail: str
    url: str | None = None


class DataFlow(BaseModel):
    indicative: Literal[True] = True
    stages: list[SourceStage]
