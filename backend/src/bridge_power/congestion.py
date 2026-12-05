"""Postcode lookup over the netcongestie-nl v1.0.0 client.

Queue, capacity, and relief year are the values on the area record. The API
copies them from the supply area. This client does not recompute that join.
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
    ApiArea,
    ApiBundle,
    Direction,
    NetcongestieClient,
)

JOIN_NOTE = (
    "queue_mw, capacity_mw, and relief_year are published on the v1 area record. "
    "netcongestie-nl fills them from the supply area when the name matches. "
    "This client does not recompute that join."
)


class Catalog:
    def __init__(self, bundle: ApiBundle, client: NetcongestieClient) -> None:
        self.bundle = bundle
        self.client = client
        self.mode: Literal["fixture", "live"] = "live" if bundle.live else "fixture"
        self.by_pc4: dict[str, list[AreaRecord]] = {}
        for area in bundle.areas:
            self._remember(area)

    def areas_for(self, pc4: str) -> list[AreaRecord]:
        self._load(pc4)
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
        relief, queue = _notes(primary)
        return CongestionView(
            primary=primary,
            others=ranked[1:],
            snapshot_date=(self.bundle.meta.snapshot_date or "")[:10],
            retrieved_at=self.bundle.meta.retrieved_at or "",
            content_hash=self.bundle.meta.content_hash or "",
            mixed_colours=False,
            relief_note=relief,
            queue_note=queue,
            join_note=JOIN_NOTE,
            figures=_figures(primary),
            data_mode=self.mode,
        )

    def known(self) -> list[AreaRecord]:
        rows = [area for areas in self.by_pc4.values() for area in areas]
        rows.sort(key=lambda area: (area.pc4, area.operator))
        return rows

    def search(self, text: str, *, limit: int, offset: int) -> tuple[int, list[AreaRecord]]:
        needle = text.casefold().strip()
        if self.mode == "live" and needle.isdigit() and len(needle) == 4:
            self._load(needle)
        red = [area for areas in self.by_pc4.values() for area in areas if area.status == "red"]
        if needle:
            red = [area for area in red if _hit(area, needle)]
        red.sort(key=lambda area: (area.pc4, area.operator))
        return len(red), red[offset : offset + limit]

    def grid(self) -> GridIndex:
        points = [
            MapPoint(
                pc4=area.pc4,
                operator=area.operator,
                status=area.status,
                municipality=area.municipality,
                lat=area.lat,
                lon=area.lon,
                record_url=area.record_url or "",
                map_url=area.map_url or "",
            )
            for areas in self.by_pc4.values()
            for area in areas
            if area.lat is not None and area.lon is not None
        ]
        changes = self.bundle.changes
        return GridIndex(
            mode=self.mode,
            api_base=API_BASE,
            retrieved_at=self.bundle.meta.retrieved_at or "",
            content_hash=self.bundle.meta.content_hash or "",
            checked_on=self.bundle.index.snapshot_date or "",
            note=self.bundle.note,
            history_note=changes.note or "No history note.",
            recent_changes=[item.id for item in changes.changes],
            points=points,
        )

    def flow(self) -> DataFlow:
        refreshed = self.bundle.meta.retrieved_at
        stages = [
            SourceStage(
                id=source.id or "source",
                name=source.title or source.id or "Upstream source",
                status="published",
                refreshed_at=refreshed,
                detail=source.license,
                url=source.source_url,
            )
            for source in self.bundle.meta.sources
        ]
        stages.append(
            SourceStage(
                id="netcongestie",
                name="netcongestie-nl API v1.0.0",
                status="live" if self.bundle.live else "fixture",
                refreshed_at=refreshed,
                detail=self.bundle.note,
                url=API_BASE,
            )
        )
        stages.append(
            SourceStage(
                id="agent",
                name="Bridge Power agent",
                status="local",
                refreshed_at=None,
                detail="Reads validated v1 records, then runs sizing in code.",
                url=None,
            )
        )
        return DataFlow(stages=stages)

    def _load(self, pc4: str) -> None:
        if pc4 in self.by_pc4:
            return
        for ref in self.bundle.postcodes.postcodes.get(pc4, []):
            self._remember(self.client.area(ref.url))

    def _remember(self, area: ApiArea) -> None:
        if area.area_type != "postcode4":
            return
        record = _record(area)
        self.by_pc4.setdefault(record.pc4, [])
        if any(existing.record_id == record.record_id for existing in self.by_pc4[record.pc4]):
            return
        self.by_pc4[record.pc4].append(record)


def open_catalog(*, demo: bool) -> Catalog:
    client = NetcongestieClient(demo=demo)
    return Catalog(client.load(), client)


def _record(area: ApiArea) -> AreaRecord:
    direction = area.offtake or Direction(
        status=None,
        status_code=None,
        queue_mw=None,
        queue_requests=None,
        relief_year=None,
        capacity_mw=None,
    )
    return AreaRecord(
        pc4=area.area_id,
        operator=area.operator,
        status=direction.status,
        status_code=direction.status_code,
        status_label_nl=direction.status_label_nl,
        area_name=area.area_name,
        municipality=area.municipality,
        province=area.province,
        lat=area.lat,
        lon=area.lon,
        supply_matched=area.supply_area_id is not None,
        supply_id=area.supply_area_id,
        queue_mw=direction.queue_mw,
        queue_requests=direction.queue_requests,
        capacity_mw=direction.capacity_mw,
        relief_year=direction.relief_year,
        record_id=area.id,
        record_url=area.url,
        map_url=area.map_url,
        licence=area.license,
        licence_url=area.license_url,
        snapshot_at=area.retrieved_at,
    )


def _notes(area: AreaRecord) -> tuple[str, str]:
    name = area.area_name or area.pc4
    if area.relief_year is None:
        relief = f"{name} does not publish relief_year."
    else:
        relief = (
            f"{name} publishes relief_year {area.relief_year}. "
            "That year is on the area record, copied from the supply area when the name matches."
        )
    if area.queue_mw is None and area.queue_requests is None:
        queue = f"{name} publishes no queue fields."
    else:
        parts: list[str] = []
        if area.queue_mw is not None:
            parts.append(f"queue_mw {area.queue_mw:g}")
        if area.queue_requests is not None:
            parts.append(f"queue_requests {area.queue_requests:g}")
        queue = f"{name} publishes " + " and ".join(parts) + "."
    return relief, queue


def _figures(area: AreaRecord) -> list[Figure]:
    record_id = area.record_id or ""
    record_link = area.record_url or ""
    shared = (
        "netcongestie-nl",
        area.operator,
        area.snapshot_at or "",
        area.licence or "",
        area.licence_url,
        area.map_url or "",
    )
    return [
        _figure("status", area.status, record_id, record_link, *shared),
        _figure(
            "queue_mw",
            None if area.queue_mw is None else _num(area.queue_mw),
            record_id,
            record_link,
            *shared,
        ),
        _figure(
            "relief_year",
            None if area.relief_year is None else str(area.relief_year),
            record_id,
            record_link,
            *shared,
        ),
        _figure(
            "capacity_mw",
            None if area.capacity_mw is None else _num(area.capacity_mw),
            record_id,
            record_link,
            *shared,
        ),
    ]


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


def _num(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def _rank(area: AreaRecord) -> tuple[int, int, int]:
    code = area.status_code if area.status_code is not None else -1
    year = 1 if area.relief_year is not None else 0
    matched = 1 if area.supply_matched else 0
    return (code, year, matched)


def _hit(area: AreaRecord, needle: str) -> bool:
    return (
        needle in area.pc4.casefold()
        or needle in area.operator.casefold()
        or needle in (area.municipality or "").casefold()
        or needle in (area.province or "").casefold()
        or needle in (area.area_name or "").casefold()
    )
