"""Postcode lookup over the netcongestie-nl client.

Queue and relief year are attached only when the postcode area name matches a
supply-area id. They stay supply-area figures.
"""

from __future__ import annotations

from typing import Literal

from bridge_power.models import (
    AreaRecord,
    CongestionView,
    DataFlow,
    Figure,
    GridIndex,
    MapPoint,
    SourceStage,
)
from bridge_power.netcongestie import (
    API_BASE,
    ApiBundle,
    ApiRecord,
    NetcongestieClient,
    map_url,
    record_url,
)

JOIN_NOTE = (
    "Queue, capacity, and expected_year_resolved are copied from a supply-area "
    "row when the operator matches and the postcode area name equals that supply "
    "id, or starts with the id and a space. Otherwise those fields stay unpublished."
)


class Catalog:
    def __init__(self, bundle: ApiBundle) -> None:
        self.bundle = bundle
        self.mode: Literal["fixture", "live"] = _mode(bundle.live)
        self.areas = _areas(bundle)
        self.by_pc4: dict[str, list[AreaRecord]] = {}
        for area in self.areas:
            self.by_pc4.setdefault(area.pc4, []).append(area)

    def areas_for(self, pc4: str) -> list[AreaRecord]:
        return list(self.by_pc4.get(pc4, []))

    def view(self, pc4: str, operator: str | None = None) -> CongestionView:
        rows = self.areas_for(pc4)
        if operator:
            wanted = operator.casefold()
            rows = [row for row in rows if row.operator.casefold() == wanted]
        if not rows:
            raise KeyError(pc4 if not operator else f"{pc4} / {operator}")
        ranked = sorted(rows, key=_rank, reverse=True)
        primary = ranked[0]
        mixed = len([key for key, count in primary.status_counts.items() if count]) > 1
        supply = primary.area_name or primary.supply_id
        if not primary.supply_matched:
            relief = (
                "No supply-area row matches this postcode name, so the snapshot "
                "has no queue and no relief year here."
            )
            queue = relief
        elif primary.expected_year_resolved is None:
            relief = (
                f"Supply area {supply} matches on name, and it does not publish "
                "expected_year_resolved."
            )
            queue = _queue_sentence(primary, supply)
        else:
            relief = (
                f"Supply area {supply} matches on name. "
                f"expected_year_resolved is {primary.expected_year_resolved}. "
                "That year is the supply area, not the postcode alone."
            )
            queue = _queue_sentence(primary, supply)
        return CongestionView(
            primary=primary,
            others=ranked[1:],
            snapshot_date=self.bundle.meta.retrieved_at[:10],
            retrieved_at=self.bundle.meta.retrieved_at,
            content_hash=self.bundle.meta.content_hash,
            mixed_colours=mixed,
            relief_note=relief,
            queue_note=queue,
            join_note=JOIN_NOTE,
            figures=_figures(primary),
            data_mode=self.mode,
        )

    def search(self, text: str, *, limit: int, offset: int) -> tuple[int, list[AreaRecord]]:
        needle = text.casefold().strip()
        red = [area for area in self.areas if area.status == "red"]
        if needle:
            red = [area for area in red if _hit(area, needle)]
        red.sort(key=lambda area: (area.pc4, area.operator))
        return len(red), red[offset : offset + limit]

    def grid(self) -> GridIndex:
        history = self.bundle.history
        changes = [str(item.get("id", "change")) for item in history.month_changes]
        return GridIndex(
            mode=self.mode,
            api_base=self.bundle.base_url,
            retrieved_at=self.bundle.meta.retrieved_at,
            content_hash=self.bundle.meta.content_hash,
            checked_on=self.bundle.checked_on,
            note=self.bundle.note,
            history_note=history.note or "No history note.",
            recent_changes=changes,
            points=[
                MapPoint(
                    pc4=area.pc4,
                    operator=area.operator,
                    status=area.status,
                    municipality=area.municipality,
                    lat=area.lat,
                    lon=area.lon,
                    record_url=area.record_url or "",
                    map_url=area.map_url or map_url(area.pc4),
                )
                for area in self.areas
                if area.lat is not None and area.lon is not None
            ],
        )

    def flow(self) -> DataFlow:
        stages: list[SourceStage] = []
        for source in self.bundle.meta.sources:
            stages.append(
                SourceStage(
                    id=source.id,
                    name=source.title,
                    status="published",
                    refreshed_at=source.retrieved_at,
                    detail=source.license,
                    url=source.source_url,
                )
            )
        stages.append(
            SourceStage(
                id="netcongestie",
                name="netcongestie-nl API v1",
                status="live" if self.bundle.live else "fixture",
                refreshed_at=self.bundle.meta.retrieved_at,
                detail=self.bundle.note,
                url=self.bundle.base_url,
            )
        )
        stages.append(
            SourceStage(
                id="agent",
                name="Bridge Power agent",
                status="local",
                refreshed_at=None,
                detail="Reads the validated bundle, then runs sizing in code.",
                url=None,
            )
        )
        return DataFlow(stages=stages)


def open_catalog(*, demo: bool) -> Catalog:
    return Catalog(NetcongestieClient(demo=demo).load())


def _areas(bundle: ApiBundle) -> list[AreaRecord]:
    supplies = [
        row
        for row in bundle.records
        if row.area_type == "supply_area" and row.direction == "offtake"
    ]
    areas: list[AreaRecord] = []
    for row in bundle.records:
        if row.area_type != "postcode4" or row.direction != "offtake":
            continue
        supply = _match_supply(row, supplies)
        areas.append(_area(row, supply))
    return areas


def _match_supply(row: ApiRecord, supplies: list[ApiRecord]) -> ApiRecord | None:
    name = (row.area_name or "").casefold()
    operator = row.operator.casefold()
    found: ApiRecord | None = None
    for supply in supplies:
        if supply.operator.casefold() != operator:
            continue
        code = supply.area_id.casefold()
        label = (supply.area_name or "").casefold()
        if not code or len(code) < 2:
            continue
        matched = name == code or name == label or name.startswith(code + " ") or name.startswith(code + "-")
        if not matched:
            continue
        if found is None or (
            found.expected_year_resolved is None and supply.expected_year_resolved is not None
        ):
            found = supply
    return found


def _area(row: ApiRecord, supply: ApiRecord | None) -> AreaRecord:
    return AreaRecord(
        pc4=row.area_id,
        operator=row.operator,
        status=row.status,
        status_code=row.status_code,
        status_label_nl=row.status_label_nl,
        area_name=row.area_name,
        municipality=row.municipality,
        province=row.province,
        lat=row.lat,
        lon=row.lon,
        pc6_count=row.pc6_count,
        status_counts=row.status_counts or {},
        supply_matched=supply is not None,
        supply_id=supply.id if supply else None,
        queue_mw=supply.queue_mw if supply else None,
        queue_requests=supply.queue_requests if supply else None,
        capacity_mw=supply.capacity_mw if supply else None,
        required_mw=supply.required_mw if supply else None,
        expected_year_resolved=supply.expected_year_resolved if supply else None,
        supply_detail_url=supply.detail_url if supply else None,
        record_id=row.id,
        record_url=record_url(row.id, API_BASE),
        map_url=map_url(row.area_id),
        licence=row.license,
        licence_url=row.license_url,
        snapshot_at=row.retrieved_at,
    )


def _figures(area: AreaRecord) -> list[Figure]:
    supply_id = area.supply_id or area.record_id or ""
    supply_url = record_url(supply_id) if area.supply_id else (area.record_url or "")
    shared = (
        "netcongestie-nl",
        area.operator,
        area.snapshot_at or "",
        area.licence or "",
        area.licence_url,
        area.map_url or map_url(area.pc4),
    )
    status = _figure("status", area.status, area.record_id or "", area.record_url or "", *shared)
    queue = _figure(
        "queue_mw",
        None if area.queue_mw is None else _num(area.queue_mw),
        supply_id,
        supply_url,
        *shared,
    )
    year = _figure(
        "expected_year_resolved",
        None if area.expected_year_resolved is None else str(area.expected_year_resolved),
        supply_id,
        supply_url,
        *shared,
    )
    capacity = _figure(
        "capacity_mw",
        None if area.capacity_mw is None else _num(area.capacity_mw),
        supply_id,
        supply_url,
        *shared,
    )
    return [status, queue, year, capacity]


def _figure(
    field: str,
    value: str | None,
    record_id: str,
    record_link: str,
    dataset: str,
    operator: str,
    snapshot_at: str,
    licence: str,
    licence_url: str | None,
    map_link: str,
) -> Figure:
    return Figure(
        field=field,
        value=value,
        dataset=dataset,
        operator=operator,
        snapshot_at=snapshot_at,
        licence=licence,
        licence_url=licence_url,
        record_id=record_id,
        record_url=record_link,
        map_url=map_link,
    )


def _mode(live: bool) -> Literal["fixture", "live"]:
    if live:
        return "live"
    return "fixture"


def _num(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def _rank(area: AreaRecord) -> tuple[int, int, int]:
    code = area.status_code if area.status_code is not None else -1
    year = 1 if area.expected_year_resolved is not None else 0
    matched = 1 if area.supply_matched else 0
    return (code, year, matched)


def _queue_sentence(area: AreaRecord, supply: str | None) -> str:
    if area.queue_mw is None and area.queue_requests is None:
        return f"Supply area {supply} publishes no queue fields."
    parts: list[str] = []
    if area.queue_mw is not None:
        parts.append(f"queue_mw {area.queue_mw:g}")
    if area.queue_requests is not None:
        parts.append(f"queue_requests {area.queue_requests:g}")
    return f"Supply area {supply} publishes " + " and ".join(parts) + "."


def _hit(area: AreaRecord, needle: str) -> bool:
    return (
        needle in area.pc4.casefold()
        or needle in area.operator.casefold()
        or needle in (area.municipality or "").casefold()
        or needle in (area.province or "").casefold()
        or needle in (area.area_name or "").casefold()
    )
