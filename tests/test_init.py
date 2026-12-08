"""Tests mit echtem Home Assistant: Einrichtung, Sensoren, Statistik, Reauth."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from homeassistant import config_entries
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.eda_portal.api import EdaAuthError
from custom_components.eda_portal.const import CONF_COMMUNITY_ID, DOMAIN

FROZEN = "2026-12-05 11:00:00+00:00"


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id="testEc123",
        title="EEG RC999999",
        data={"email": "a@b.at", "password": "x", CONF_COMMUNITY_ID: "testEc123"},
    )


async def test_config_flow(hass: HomeAssistant, mock_client) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("custom_components.eda_portal.async_setup_entry", _ok)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"email": "a@b.at", "password": "x"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "EEG RC999999"
    assert result["data"][CONF_COMMUNITY_ID] == "testEc123"


async def _ok(*_args) -> bool:
    return True


async def test_config_flow_bad_password(hass: HomeAssistant, mock_client) -> None:
    mock_client.login.side_effect = EdaAuthError("nope")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"email": "a@b.at", "password": "falsch"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


@pytest.mark.freeze_time(FROZEN)
async def test_setup_sensors_and_statistics(
    recorder_mock, hass: HomeAssistant, mock_client, entry: MockConfigEntry
) -> None:
    await hass.config.async_set_time_zone("Europe/Vienna")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED

    states = {s.entity_id: s for s in hass.states.async_all("sensor")}
    # 34 Gemeinschaft + Dashboard-Daten + 6 Zählpunkte x 16
    assert len(states) == 34 + 1 + 6 * 16, sorted(states)

    def find(fragment: str):
        hits = [s for eid, s in states.items() if fragment in eid]
        assert hits, f"{fragment} nicht gefunden in {sorted(states)}"
        return hits[0]

    shared_prev = find("eeg_rc999999_shared_last_month")
    assert round(float(shared_prev.state), 1) == 77.4
    last_day = find("eeg_rc999999_last_complete_data_day")
    assert last_day.state == "2026-12-03"
    quote = find("verbrauch_a_community_share_this_month")
    assert float(quote.state) > 0

    # Langzeitstatistik aus Viertelstunden (nur Zählpunkt A hat sie in den Testdaten)
    await async_wait_recording_done(hass)
    sid = "eda_portal:at0099000000000000000000000000000_bezug_eeg"
    stats = await recorder_mock.async_add_executor_job(
        statistics_during_period, hass, datetime(2026, 11, 1, tzinfo=timezone.utc), None,
        {sid}, "hour", None, {"sum", "state"})
    rows = stats.get(sid)
    assert rows and len(rows) == 24
    # 2.12. 00:00 Wiener Zeit = 1.12. 23:00 UTC
    assert datetime.fromtimestamp(rows[0]["start"], tz=timezone.utc) == datetime(2026, 12, 1, 23, tzinfo=timezone.utc)
    assert abs(rows[-1]["sum"] - 3.04) < 0.02


async def test_auth_failure_starts_reauth(hass: HomeAssistant, mock_client, entry: MockConfigEntry) -> None:
    mock_client.community.side_effect = EdaAuthError("abgelaufen")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert any(f["context"]["source"] == "reauth" for f in flows)


@pytest.mark.freeze_time(FROZEN)
async def test_statistics_fallback_per_day(
    recorder_mock, hass: HomeAssistant, mock_client, entry: MockConfigEntry
) -> None:
    """Liefert das Portal Viertelstunden nur tageweise, wird tageweise abgefragt."""
    await hass.config.async_set_time_zone("Europe/Vienna")
    original = mock_client.meterpoint_series.side_effect

    async def only_single_days(cid, zp, part, start, end, group_by):
        if group_by == "quarterHour" and start != end:
            return []
        return await original(cid, zp, part, start, end, group_by)

    mock_client.meterpoint_series.side_effect = only_single_days
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    await async_wait_recording_done(hass)
    sid = "eda_portal:at0099000000000000000000000000000_bezug_gesamt"
    stats = await recorder_mock.async_add_executor_job(
        statistics_during_period, hass, datetime(2026, 11, 1, tzinfo=timezone.utc), None,
        {sid}, "hour", None, {"sum"})
    assert len(stats.get(sid, [])) == 24
    assert abs(stats[sid][-1]["sum"] - 20.381) < 0.02


@pytest.mark.freeze_time(FROZEN)
async def test_month_select_and_buttons(
    recorder_mock, hass: HomeAssistant, mock_client, entry: MockConfigEntry
) -> None:
    await hass.config.async_set_time_zone("Europe/Vienna")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    select = hass.states.get("select.sonnenfenster_period")
    assert select is not None and select.state == "2026-11"
    assert select.attributes["options"][0] == "2026-12"
    assert hass.states.get("select.sonnenfenster_view").state == "month"
    shared_sel = "sensor.eeg_rc999999_shared_selected_period"
    assert round(float(hass.states.get(shared_sel).state), 1) == 77.4
    assert hass.states.get(shared_sel).attributes["zeitraum"] == "2026-11"

    # Anderen Monat wählen: Quote leer (keine Daten), Auswahl folgt
    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": "select.sonnenfenster_period", "option": "2025-03"}, blocking=True)
    assert hass.states.get("select.sonnenfenster_period").state == "2025-03"
    assert float(hass.states.get(shared_sel).state) == 0

    # Taste „Weiter“ springt einen Monat weiter
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.sonnenfenster_next"}, blocking=True)
    assert hass.states.get("select.sonnenfenster_period").state == "2025-04"

    # Jahr: Ansicht wechseln nimmt das Jahr mit, Zurück geht ein Jahr zurück
    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": "select.sonnenfenster_view", "option": "year"}, blocking=True)
    assert hass.states.get("select.sonnenfenster_period").state == "2025"
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.sonnenfenster_next"}, blocking=True)
    assert hass.states.get("select.sonnenfenster_period").state == "2026"
    assert hass.states.get(shared_sel).attributes["ansicht"] == "year"

    # Tag: vom Jahr 2026 auf gestern, Zurück geht einen Tag zurück
    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": "select.sonnenfenster_view", "option": "day"}, blocking=True)
    day = hass.states.get("select.sonnenfenster_period").state
    assert len(day) == 10
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.sonnenfenster_previous"}, blocking=True)
    assert hass.states.get("select.sonnenfenster_period").state < day


@pytest.mark.freeze_time(FROZEN)
async def test_dashboard_templates(
    recorder_mock, hass: HomeAssistant, mock_client, entry: MockConfigEntry
) -> None:
    from pathlib import Path

    import yaml
    from homeassistant.helpers.template import Template

    await hass.config.async_set_time_zone("Europe/Vienna")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    state = hass.states.get("sensor.sonnenfenster_dashboard")
    assert state is not None and state.state == "2026-11"
    assert round(state.attributes["shared"], 1) == 77.4
    assert hass.states.get("select.sonnenfenster_period") is not None
    assert hass.states.get("select.sonnenfenster_view") is not None
    assert hass.states.get("button.sonnenfenster_next") is not None

    board = yaml.safe_load((Path(__file__).parents[1] / "dashboards/sonnenfenster.yaml").read_text())
    rendered = []

    def walk(card):
        if card.get("type") == "markdown":
            rendered.append(Template(card["content"], hass).async_render(parse_result=False))
        for sub in card.get("cards", []):
            walk(sub)

    for section in board["views"][0]["sections"]:
        for card in section["cards"]:
            walk(card)
    text = "\n".join(rendered)
    assert "77,4 kWh" in text
    assert "Erzeuger" in text and "Verbraucher" in text and "Vormonat" in text
    assert "█" in text


@pytest.mark.freeze_time(FROZEN)
async def test_sankey_image(
    recorder_mock, hass: HomeAssistant, mock_client, entry: MockConfigEntry
) -> None:
    from homeassistant.components.image import async_get_image

    await hass.config.async_set_time_zone("Europe/Vienna")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    image = await async_get_image(hass, "image.sonnenfenster_sankey")
    assert image.content_type == "image/svg+xml"
    svg = image.content.decode()
    assert "77,4 kWh" in svg and "64,4 kWh" in svg
    assert svg.startswith("<svg") and svg.endswith("</svg>")


@pytest.mark.freeze_time(FROZEN)
async def test_sankey_total_image(
    recorder_mock, hass: HomeAssistant, mock_client, entry: MockConfigEntry
) -> None:
    from homeassistant.components.image import async_get_image

    await hass.config.async_set_time_zone("Europe/Vienna")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    svg = (await async_get_image(hass, "image.sonnenfenster_sankey_total")).content.decode()
    assert "Netzbezug" in svg and "1.125,8 kWh" in svg and "Ins Netz" in svg


@pytest.mark.freeze_time(FROZEN)
async def test_sankey_year_image(
    recorder_mock, hass: HomeAssistant, mock_client, entry: MockConfigEntry
) -> None:
    from homeassistant.components.image import async_get_image

    await hass.config.async_set_time_zone("Europe/Vienna")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    svg = (await async_get_image(hass, "image.sonnenfenster_sankey_year")).content.decode()
    assert svg.startswith("<svg") and "kWh" in svg
