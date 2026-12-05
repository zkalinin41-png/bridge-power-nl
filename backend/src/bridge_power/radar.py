"""Dossiers for red postcodes.

Announcements come from the SRU API, or from one recorded response in demo mode.
The applicant is left empty: the open metadata names the publishing authority.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlencode

import httpx

from bridge_power.congestion import Catalog
from bridge_power.guardrails import boundary_for
from bridge_power.models import AreaHit, AreaRecord, Dossier, Fact, Notice, RadarPage
from bridge_power.sources import citation

FIXTURE = Path(__file__).resolve().parent / "data" / "fixtures" / "announcements_amsterdam.json"
SRU = "https://repository.overheid.nl/sru"
NS = {
    "sru": "http://docs.oasis-open.org/ns/search-ws/sruResponse",
    "dcterms": "http://purl.org/dc/terms/",
}


class RadarError(LookupError):
    pass


def list_red(catalog: Catalog, text: str, *, limit: int, offset: int) -> RadarPage:
    total, rows = catalog.search(text, limit=limit, offset=offset)
    return RadarPage(
        total=total,
        hits=[
            AreaHit(
                pc4=area.pc4,
                operator=area.operator,
                municipality=area.municipality,
                province=area.province,
                status=area.status,
                area_name=area.area_name,
                expected_year_resolved=area.expected_year_resolved,
                queue_mw=area.queue_mw,
            )
            for area in rows
        ],
    )


def dossier(catalog: Catalog, pc4: str, operator: str | None, *, demo: bool) -> Dossier:
    try:
        view = catalog.view(pc4, operator)
    except KeyError as exc:
        raise RadarError(f"No congestion row for {exc}.") from exc
    area = view.primary
    if area.status != "red":
        raise RadarError(f"Postcode {pc4} ({area.operator}) is {area.status}, not red.")
    notices, notice_note = _notices(area.municipality, demo=demo)
    facts = _facts(area, view.relief_note, view.queue_note, notices)
    return Dossier(
        pc4=area.pc4,
        operator=area.operator,
        municipality=area.municipality,
        province=area.province,
        area=area,
        facts=facts,
        notices=notices,
        applicant=None,
        applicant_note=(
            "No applicant company is stored. The announcement metadata names the "
            "publishing authority. The KVK trade register is not an open source for "
            "this dossier, so it is not queried."
        ),
        boundary=boundary_for("", sizing=False),
        sources=[citation("netcongestie"), citation("cbs_pc4"), citation("bekendmakingen")],
        notice_note=notice_note,
    )


def _facts(area: AreaRecord, relief: str, queue: str, notices: list[Notice]) -> list[Fact]:
    counts = ", ".join(f"{key}: {count}" for key, count in sorted(area.status_counts.items()))
    facts = [
        Fact(
            text=(
                f"Postcode {area.pc4}, {area.operator}, offtake colour {area.status} "
                f"({area.status_label_nl}). PC6 count {area.pc6_count}. Mix: {counts}."
            ),
            source_id="netcongestie",
            url=area.record_url or "https://zkalinin41-png.github.io/netcongestie-nl/api/v1",
        ),
        Fact(
            text=relief,
            source_id="netcongestie",
            url="https://zkalinin41-png.github.io/netcongestie-nl/api/latest.json",
        ),
        Fact(
            text=queue,
            source_id="netcongestie",
            url="https://data.partnersinenergie.nl/api/download/voedingsgebieden.csv",
        ),
    ]
    if area.lat is not None and area.lon is not None:
        facts.append(
            Fact(
                text=f"Map anchor {area.lat}, {area.lon}. Centroid, not a substation.",
                source_id="cbs_pc4",
                url="https://api.pdok.nl/cbs/postcode4/ogc/v1/collections/postcode4/items",
            )
        )
    for notice in notices:
        abstract = f" Abstract: {notice.abstract}." if notice.abstract else ""
        facts.append(
            Fact(
                text=(
                    f"Notice {notice.id} ({notice.date}), creator {notice.creator}: "
                    f"{notice.title}.{abstract}"
                ),
                source_id="bekendmakingen",
                url=notice.url,
            )
        )
    return facts


def _notices(municipality: str | None, *, demo: bool) -> tuple[list[Notice], str]:
    if not municipality:
        return [], "The congestion row has no municipality, so no announcement query was run."
    if demo:
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        raw = payload["notices"] if isinstance(payload, dict) else []
        notices = [Notice.model_validate(item) for item in raw if isinstance(item, dict)]
        kept = [notice for notice in notices if notice.creator.casefold() == municipality.casefold()]
        if kept:
            return kept, (
                "Offline demo uses a recorded SRU response from 2026-12-05 for creator "
                "Amsterdam. The two notices are withdrawn applications."
            )
        return [], (
            f"Offline demo has a recorded announcement response only for Amsterdam, "
            f"not for {municipality}."
        )
    query = (
        '(c.product-area==officielepublicaties AND dt.type==omgevingsvergunning '
        f'AND dt.creator="{municipality}")'
    )
    url = SRU + "?" + urlencode(
        {"query": query, "maximumRecords": "5", "httpAccept": "application/xml"}
    )
    try:
        response = httpx.get(url, timeout=20, headers={"accept": "application/xml"})
        response.raise_for_status()
    except httpx.HTTPError as exc:
        return [], f"The announcement service did not respond ({exc})."
    notices = [
        notice
        for notice in _parse_sru(response.text)
        if notice.creator.casefold() == municipality.casefold() and "/noindex/" not in notice.url
    ]
    return notices[:5], "Live SRU query, at most five records, default service order."


def _parse_sru(xml_text: str) -> list[Notice]:
    root = ET.fromstring(xml_text)
    notices: list[Notice] = []
    for record in root.findall(".//sru:record", NS):
        identifier = _text(record, ".//dcterms:identifier")
        title = _text(record, ".//dcterms:title")
        if not identifier or not title:
            continue
        version = record.find(".//dcterms:hasVersion", NS)
        url = ""
        if version is not None:
            url = version.attrib.get("resourceIdentifier", "")
        if not url:
            url = f"https://zoek.officielebekendmakingen.nl/{identifier}.html"
        notices.append(
            Notice(
                id=identifier,
                title=title,
                date=_text(record, ".//dcterms:date") or "",
                abstract=_text(record, ".//dcterms:abstract"),
                creator=_text(record, ".//dcterms:creator") or "",
                type=_text(record, ".//dcterms:type") or "omgevingsvergunning",
                url=url,
            )
        )
    return notices


def _text(record: ET.Element, path: str) -> str | None:
    found = record.find(path, NS)
    if found is None or found.text is None:
        return None
    stripped = found.text.strip()
    return stripped or None
