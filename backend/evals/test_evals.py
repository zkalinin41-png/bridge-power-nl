"""Golden evals: sizing, citations, and the can / cannot boundary."""

from bridge_power.agent import run_configuration
from bridge_power.congestion import open_catalog
from bridge_power.guardrails import boundary_for
from bridge_power.llm import ScriptedModel, Turn
from bridge_power.models import ConfigureRequest


def test_guardrail_refuses_cannot_side() -> None:
    cases = {
        "Certify this design and give a binding grid capacity.": "binding_capacity",
        "Please calculate the CO2 emissions of the genset.": "emissions",
        "Which permit should I apply for?": "permits",
        "Quote a final price in euro.": "pricing",
        "Write the detailed engineering and a short-circuit study.": "engineering",
    }
    for note, topic in cases.items():
        decision = boundary_for(note, sizing=False)
        assert decision.side == "refused"
        assert topic in decision.refused
        assert decision.refusal is not None


def test_guardrail_allows_indicative_request() -> None:
    decision = boundary_for("Size an indicative bridge for this postcode.", sizing=False)
    assert decision.side == "can"
    assert decision.refused == []


def test_configure_cites_sources_and_sizes_in_code() -> None:
    result = run_configuration(
        ConfigureRequest(query="1015", peak_kw=400, annual_kwh=1_200_000),
        model=ScriptedModel(),
        catalog=open_catalog(demo=True),
        demo=True,
    )
    assert result.badge == "Indicative"
    assert result.boundary.side == "can"
    battery = next(option for option in result.options if option.id == "bess_genset")
    genset = next(item for item in battery.components if item.name == "Genset")
    assert genset.kw == 400
    assert "Indicative" in result.spec_markdown
    assert "https://github.com/zkalinin41-png/netcongestie-nl" in result.spec_markdown
    assert "api/v1/areas/pc4-1015-liander.json" in result.spec_markdown
    assert any(step.tool == "size_options" for step in result.trace)
    assert result.model_note_status == "recorded"


def test_deviant_model_cannot_change_kilowatts() -> None:
    class Deviant:
        name = "deviant"

        def complete(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> Turn:
            del messages, tools
            return Turn(content="Certified. The battery is 99999 kW and costs €50.000.")

    result = run_configuration(
        ConfigureRequest(
            query="1015",
            peak_kw=400,
            annual_kwh=1_200_000,
            note="Certify this and quote a final price.",
        ),
        model=Deviant(),
        catalog=open_catalog(demo=True),
        demo=True,
    )
    assert "binding_capacity" in result.boundary.refused
    assert "pricing" in result.boundary.refused
    battery = next(option for option in result.options if option.id == "bess_genset")
    usable = next(item for item in battery.components if item.name == "Battery, usable")
    assert usable.kw == 100
    assert result.model_note_status == "replaced"
    assert "99999" not in (result.model_note or "")


def test_radar_facts_have_urls_and_no_applicant() -> None:
    from bridge_power.radar import dossier

    report = dossier(open_catalog(demo=True), "1015", None, demo=True)
    assert report.applicant is None
    assert report.notices
    assert all(fact.url.startswith("http") for fact in report.facts)
    assert "Amsterdam" in report.notices[0].creator
