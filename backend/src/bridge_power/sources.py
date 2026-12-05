"""Citations for every figure the product shows.

Each entry is something this repository actually read. Lead times and queues
are not copied from memory. Where a page has no open-data licence, the entry
says so and the product only quotes it.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class Citation(BaseModel):
    id: str
    title: str
    url: str
    licence: str
    licence_url: str | None = None
    note: str


ENEXIS_WAIT_SENTENCE = (
    "De verwachte wachttijd voor transportcapaciteit kan in sommige regio's oplopen tot 10 jaar."
)

# Apostrophes in the PDF summary are U+2019. The sentences are joined across line breaks.
WKK_LEAD_SENTENCE = (
    "Ook zijn levertijden voor nieuwe WKK\u2019s opgelopen tot meer dan drie jaar."
)

WKK_SCOPE_SENTENCE = (
    "De WKK-Barometer voorjaar 2026 laat zien dat gasmotor-WKK\u2019s in de glastuinbouw "
    "richting 2035 belangrijk blijven."
)

ATTRIBUTION_GRID = (
    "gezamenlijke netbeheerders 2026. De gezamenlijke regionale netbeheerders "
    "behouden hun intellectuele eigendomsrechten (zoals het databankenrecht)."
)

CAN: tuple[str, ...] = (
    "Indicative sizing in kW and kWh",
    "Timeline comparison against a published relief year",
    "Spec-sheet drafts for a sales engineer",
    "Lookups in the congestion snapshot, PDOK, and open announcements",
)

CANNOT: tuple[str, ...] = (
    "A binding grid-capacity answer",
    "Detailed engineering",
    "Permits",
    "Emissions",
    "Final pricing",
)


CITATIONS: dict[str, Citation] = {
    "netcongestie": Citation(
        id="netcongestie",
        title="netcongestie-nl snapshot 2026-12-04",
        url="https://github.com/zkalinin41-png/netcongestie-nl",
        licence=(
            "Dataset terms: Energie Dataportaal open-omgeving gebruiksvoorwaarden "
            "(17 April 2025). The dataset software is MIT. Reuse requires the "
            "attribution sentence."
        ),
        licence_url="https://data.partnersinenergie.nl/support/juridisch/algemene-gebruiksvoorwaarden/",
        note=(
            "Offtake colours, and queue, capacity, and relief_year on the v1 area record, "
            "from the published JSON. "
            + ATTRIBUTION_GRID
            + " Figures are indicative and are not a transport-capacity confirmation."
        ),
    ),
    "capaciteitskaart": Citation(
        id="capaciteitskaart",
        title="Landelijke capaciteitskaart, congestie_pc6.csv and voedingsgebieden.csv",
        url="https://data.partnersinenergie.nl/api/download/voedingsgebieden.csv",
        licence="Energie Dataportaal open-omgeving gebruiksvoorwaarden (17 April 2025)",
        licence_url="https://data.partnersinenergie.nl/support/juridisch/algemene-gebruiksvoorwaarden/",
        note=(
            "Upstream files normalised by netcongestie-nl. "
            "This repo reads the normalised JSON, not a fresh CSV download."
        ),
    ),
    "cbs_pc4": Citation(
        id="cbs_pc4",
        title="CBS Postcode4 statistieken 2024 via PDOK",
        url="https://api.pdok.nl/cbs/postcode4/ogc/v1/collections/postcode4/items",
        licence="CC BY 4.0",
        licence_url="https://creativecommons.org/licenses/by/4.0/",
        note=(
            "Map coordinates on postcode rows are centroids from this layer, "
            "carried on the netcongestie-nl snapshot. Not a substation coordinate. "
            "Centraal Bureau voor de Statistiek (CBS). CBS Postcode4 statistieken 2024 via PDOK."
        ),
    ),
    "bag_pdok": Citation(
        id="bag_pdok",
        title="PDOK Locatieserver (BAG)",
        url="https://api.pdok.nl/bzk/locatieserver/search/v3_1/free",
        licence="Creative Commons Public Domain Mark 1.0 for BAG data, as stated by Kadaster",
        licence_url="https://www.kadaster.nl/-/welke-voorwaarden-gelden-er-voor-het-gebruik-van-bag-data-7c-algemeen",
        note=(
            "Address and postcode resolution. Kadaster states that BAG data are open data "
            "under the Public Domain Mark 1.0, and that Kadaster's general terms apply to "
            "delivery of BAG products. The demo ships one recorded response for Damrak 1, Amsterdam."
        ),
    ),
    "enexis_wachtlijst": Citation(
        id="enexis_wachtlijst",
        title="Enexis, wachtlijst voor transportcapaciteit",
        url="https://www.enexis.nl/zakelijk/netcapaciteit/transportcapaciteit/wachtlijst",
        licence="Public webpage. No open-data licence is stated on the page. Quoted, not redistributed.",
        licence_url=None,
        note=(
            "Read on 2026-12-05. The page says the expected wait can reach 10 years in some "
            "regions. It also says list position follows the ACM priority framework and then "
            "the moment the contract-value request was made, or the moment the offer was "
            "completed and signed. Without a signed offer the customer is on an interest list, "
            "not the waiting list. None of that is a relief year for a postcode."
        ),
    ),
    "wkk_barometer": Citation(
        id="wkk_barometer",
        title="WKK-Barometer voorjaar 2026 (BlueTerra / Kas als Energiebron)",
        url="https://www.kasalsenergiebron.nl/content/kasalsenergiebron/docs/WKK/WKK-barometer_rapport_BlueTerra_2026.pdf",
        licence=(
            "Published PDF. No open licence was found in the pages read. "
            "One sentence is quoted and linked. The PDF is not redistributed."
        ),
        licence_url=None,
        note=(
            "Summary, read on 2026-12-05. Lead times for new CHP units have risen to more "
            "than three years, in a monitor of gas-engine CHP in greenhouse horticulture. "
            "That is the cited minimum for the WKK row. Fleet full-load hours in the same "
            "report are not used for site sizing."
        ),
    ),
    "bekendmakingen": Citation(
        id="bekendmakingen",
        title="Officiële bekendmakingen (SRU 2.0)",
        url="https://repository.overheid.nl/sru",
        licence=(
            "CC0 1.0 on the data.overheid.nl dataset record. Official laws and decisions "
            "have no copyright under Auteurswet art. 11 unless a publication says otherwise."
        ),
        licence_url="https://data.overheid.nl/dataset/officiele-bekendmakingen",
        note=(
            "Dataset owner Logius. Record checked 2026-12-05 (page updated 26 November 2026). "
            "Reuse notes: https://www.overheid.nl/help/officiele-bekendmakingen/bestanden-en-hergebruik "
            "The API is preferred to scraping. Publications whose URL contains /noindex/ are dropped. "
            "A fair-use policy applies to the service."
        ),
    ),
}


def citation(source_id: str) -> Citation:
    return CITATIONS[source_id]


def citations(*source_ids: str) -> list[Citation]:
    return [CITATIONS[source_id] for source_id in source_ids]


class BoundaryCopy(BaseModel):
    can: list[str] = Field(default_factory=lambda: list(CAN))
    cannot: list[str] = Field(default_factory=lambda: list(CANNOT))
