"""Gemeinsame Test-Fixtures."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock, enable_custom_integrations):
    """Recorder ist Abhängigkeit der Integration und muss vor hass starten."""
    yield


def load(name: str):
    return json.loads((FIXTURES / name).read_text())


def _series_for(series, zp, part, start: date, end: date, group_by):
    key = f"{'day' if group_by == 'day' else 'quarterHour'}/{part}"
    rows = series.get(zp, {}).get(key, [])
    return [r for r in rows if start.isoformat() <= r[0][:10] <= end.isoformat()]


@pytest.fixture
def mock_client():
    """EdaClient mit anonymisierten echten Portal-Antworten."""
    community = load("community.json")
    series = load("series.json")
    with patch("custom_components.eda_portal.EdaClient", autospec=True) as cls, \
            patch("custom_components.eda_portal.config_flow.EdaClient", new=cls):
        client = cls.return_value
        client.login = AsyncMock()
        client.communities = AsyncMock(return_value=[
            {"id": community["id"], "name": community["name"], "ecid": community["ecid"]}])
        client.community = AsyncMock(return_value=community)

        async def _series(cid, zp, part, start, end, group_by):
            return _series_for(series, zp, part, start, end, group_by)

        client.meterpoint_series = AsyncMock(side_effect=_series)
        yield client
