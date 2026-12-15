"""Test di config flow, sensori e calendario."""
from http import HTTPStatus

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.binable.const import API_URL, DOMAIN

from .fixtures import USER_INPUT, payload


@pytest.fixture(autouse=True)
async def _tz(hass: HomeAssistant, freezer):
    await hass.config.async_set_time_zone("Europe/Rome")
    hass.config.language = "it"
    freezer.move_to("2026-12-15 10:00:00+01:00")


async def test_flow_ok(hass, aioclient_mock):
    aioclient_mock.post(API_URL, json=payload())
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**USER_INPUT, "api_key": "k123"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Andezeno 164, Chieri"
    assert result["data"]["api_key"] == "k123"
    # parametri e header inviati
    _, url, _, headers = aioclient_mock.mock_calls[0]
    assert url.query["houseNumber"] == "164" and url.query["country"] == "IT"
    assert headers["Authorization"] == "ApiKey k123"


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"json": {"empty": True, "collections": {}}}, {"base": "address_not_covered"}),
        ({"status": HTTPStatus.NOT_FOUND, "json": {"error": "not found"}}, {"base": "address_not_covered"}),
        ({"status": HTTPStatus.UNAUTHORIZED}, {"api_key": "invalid_auth"}),
        ({"status": HTTPStatus.TOO_MANY_REQUESTS}, {"base": "rate_limited"}),
        ({"status": HTTPStatus.BAD_GATEWAY}, {"base": "cannot_connect"}),
    ],
)
async def test_flow_errors(hass, aioclient_mock, kwargs, error):
    aioclient_mock.post(API_URL, **kwargs)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == error


async def _setup(hass, aioclient_mock, **data):
    aioclient_mock.post(API_URL, json=payload())
    entry = MockConfigEntry(domain=DOMAIN, title="Andezeno 164, Chieri", data={**USER_INPUT, **data}, unique_id="x")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_sensors(hass, aioclient_mock):
    await _setup(hass, aioclient_mock)
    ids = sorted(hass.states.async_entity_ids("sensor"))
    print(ids)
    paper = hass.states.get("sensor.andezeno_164_chieri_carta_e_cartone")
    assert paper.state == "2026-12-26"
    assert paper.attributes["days_until"] == 11
    bio = hass.states.get("sensor.andezeno_164_chieri_organico")
    assert bio.state == "2026-12-15" and bio.attributes["days_until"] == 0
    assert hass.states.get("sensor.andezeno_164_chieri_raccolta_oggi").state == "Organico"
    assert hass.states.get("sensor.andezeno_164_chieri_raccolta_domani").state == "Nessuna"
    nxt = hass.states.get("sensor.andezeno_164_chieri_prossima_raccolta")
    assert nxt.state == "2026-12-15" and nxt.attributes["waste_names"] == ["Organico"]
    # tipi senza date non creano sensori
    assert not any("vetro" in i for i in ids)
    assert len(ids) == 9
    days = hass.states.get("sensor.andezeno_164_chieri_indifferenziato_giorni")
    assert days.state == "3" and days.attributes["next"] == "2026-12-18"
    assert days.attributes["unit_of_measurement"] == "d"
    assert hass.states.get("sensor.andezeno_164_chieri_organico_giorni").state == "0"


async def test_midnight_rollover(hass, aioclient_mock, freezer):
    await _setup(hass, aioclient_mock)
    freezer.move_to("2026-12-17 00:00:10+01:00")
    from pytest_homeassistant_custom_component.common import async_fire_time_changed
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.andezeno_164_chieri_raccolta_domani").state == "Indifferenziato"
    assert hass.states.get("sensor.andezeno_164_chieri_organico").state == "2026-12-22"
    assert hass.states.get("sensor.andezeno_164_chieri_indifferenziato_giorni").state == "1"


async def test_calendar(hass, aioclient_mock, hass_client):
    await _setup(hass, aioclient_mock)
    cal = hass.states.get("calendar.andezeno_164_chieri_raccolte")
    assert cal.attributes["message"] == "Organico"
    client = await hass_client()
    resp = await client.get("/api/calendars/calendar.andezeno_164_chieri_raccolte?start=2026-12-18T00:00:00%2B01:00&end=2026-12-27T00:00:00%2B01:00")
    events = await resp.json()
    assert [(e["start"]["date"], e["summary"]) for e in events] == [
        ("2026-12-18", "Indifferenziato"),
        ("2026-12-22", "Organico"),
        ("2026-12-26", "Carta e cartone"),
    ]


async def test_auth_failure_starts_reauth(hass, aioclient_mock):
    aioclient_mock.post(API_URL, status=HTTPStatus.UNAUTHORIZED)
    entry = MockConfigEntry(domain=DOMAIN, title="A", data={**USER_INPUT, "api_key": "bad"}, unique_id="x")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress()
    assert flows and flows[0]["context"]["source"] == "reauth"
    aioclient_mock.clear_requests()
    aioclient_mock.post(API_URL, json=payload())
    result = await hass.config_entries.flow.async_configure(flows[0]["flow_id"], {"api_key": "good"})
    assert result["reason"] == "reauth_successful"
    assert entry.data["api_key"] == "good"


async def test_options(hass, aioclient_mock):
    entry = await _setup(hass, aioclient_mock, api_key="old")
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"api_key": "", "scan_interval_hours": 12})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert "api_key" not in entry.data
    assert entry.options["scan_interval_hours"] == 12
    assert entry.runtime_data.update_interval.total_seconds() == 12 * 3600


async def test_keeps_data_on_rate_limit(hass, aioclient_mock):
    entry = await _setup(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.post(API_URL, status=HTTPStatus.TOO_MANY_REQUESTS, headers={"x-ratelimit-reset": "1797359593"})
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.andezeno_164_chieri_organico").state == "2026-12-15"
