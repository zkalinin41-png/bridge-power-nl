"""Resolve an address or postcode.

Demo mode uses the snapshot for a postcode and one recorded PDOK response for
Damrak 1. It does not call the network. Live mode calls PDOK Locatieserver.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import httpx

from bridge_power.congestion import Catalog
from bridge_power.models import Location

FIXTURE = Path(__file__).resolve().parent / "data" / "fixtures" / "pdok_damrak.json"
POSTCODE = re.compile(r"^(\d{4})\s*([a-zA-Z]{2})?$")
PDOK_URL = "https://api.pdok.nl/bzk/locatieserver/search/v3_1/free"


class GeocodeError(LookupError):
    pass


def resolve(query: str, *, catalog: Catalog, demo: bool) -> Location:
    cleaned = " ".join(query.strip().split())
    postcode = POSTCODE.match(cleaned)
    if postcode:
        pc4 = postcode.group(1)
        if not catalog.areas_for(pc4):
            raise GeocodeError(f"Postcode {pc4} is not in the congestion snapshot.")
        letters = postcode.group(2)
        full = f"{pc4}{letters.upper()}" if letters else pc4
        area = catalog.areas_for(pc4)[0]
        return Location(
            query=query,
            label=f"Postcode {full}",
            pc4=pc4,
            postcode=full if letters else None,
            municipality=area.municipality,
            province=area.province,
            lat=area.lat,
            lon=area.lon,
            resolver="snapshot_postcode",
            source_id="netcongestie",
        )
    folded = cleaned.casefold().replace(",", "")
    fixture = _fixture()
    fixture_key = str(fixture["query"]).casefold().replace(",", "")
    if folded == fixture_key or folded == "damrak 1 amsterdam":
        return _from_fixture(query, fixture)
    if demo:
        raise GeocodeError(
            "Offline demo resolves a four-digit postcode from the snapshot, "
            "and the recorded address Damrak 1, Amsterdam. Other addresses need live PDOK."
        )
    return _pdok(query)


def _fixture() -> dict[str, object]:
    loaded = json.loads(FIXTURE.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise GeocodeError("The PDOK fixture is not an object.")
    return loaded


def _from_fixture(query: str, fixture: dict[str, object]) -> Location:
    return Location(
        query=query,
        label=str(fixture["weergavenaam"]),
        pc4=str(fixture["pc4"]),
        postcode=str(fixture["postcode"]),
        municipality=str(fixture["municipality"]),
        province=str(fixture.get("province") or "") or None,
        lat=float(fixture["lat"]) if isinstance(fixture["lat"], (int, float)) else None,
        lon=float(fixture["lon"]) if isinstance(fixture["lon"], (int, float)) else None,
        resolver="pdok_fixture",
        source_id="bag_pdok",
    )


def _pdok(query: str) -> Location:
    try:
        response = httpx.get(PDOK_URL, params={"q": query, "rows": 1}, timeout=10)
        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPError as exc:
        raise GeocodeError(f"PDOK Locatieserver request failed: {exc}") from exc
    docs = payload.get("response", {}).get("docs", []) if isinstance(payload, dict) else []
    if not docs or not isinstance(docs[0], dict):
        raise GeocodeError(f"PDOK returned no hit for {query!r}.")
    doc = docs[0]
    postcode = doc.get("postcode")
    if not isinstance(postcode, str) or len(postcode) < 4:
        raise GeocodeError("The PDOK hit has no postcode.")
    lat, lon = _point(doc.get("centroide_ll"))
    municipality = doc.get("woonplaatsnaam")
    province = doc.get("provincienaam")
    label = doc.get("weergavenaam")
    return Location(
        query=query,
        label=label if isinstance(label, str) else postcode,
        pc4=postcode[:4],
        postcode=postcode,
        municipality=municipality if isinstance(municipality, str) else None,
        province=province if isinstance(province, str) else None,
        lat=lat,
        lon=lon,
        resolver="pdok_live",
        source_id="bag_pdok",
    )


def _point(value: object) -> tuple[float | None, float | None]:
    if not isinstance(value, str) or not value.startswith("POINT("):
        return None, None
    body = value.removeprefix("POINT(").removesuffix(")")
    parts = body.split()
    if len(parts) != 2:
        return None, None
    try:
        return float(parts[1]), float(parts[0])
    except ValueError:
        return None, None
