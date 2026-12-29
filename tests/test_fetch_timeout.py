"""Test that unresponsive servers neither block the setup nor prevent a retry.

Run with: python -m pytest tests
"""

import asyncio
from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.epex_spot.config_flow import (
    CONF_SOURCE_LIST,
    getParametersForSource,
)
from custom_components.epex_spot.const import CONFIG_VERSION, DOMAIN
from custom_components.epex_spot.EPEXSpot.EnergyCharts import EnergyCharts


@pytest.fixture(autouse=True)
def _setup(enable_custom_integrations):
    with patch("custom_components.epex_spot.SourceShell.FETCH_TIMEOUT", 0.05):
        yield


async def _hang(*args, **kwargs):
    await asyncio.Event().wait()


def _entry(source, market_area):
    return MockConfigEntry(
        domain=DOMAIN,
        version=CONFIG_VERSION,
        unique_id=f"{source} {market_area}",
        data={"source": source, "market_area": market_area, "token": "x"},
        options={"duration": 60},
    )


def _prices():
    start = int(dt_util.start_of_local_day().timestamp())
    return {
        "unix_seconds": [start + i * 900 for i in range(192)],
        "price": [float(i) for i in range(192)],
        "unit": "EUR/MWh",
    }


@pytest.mark.parametrize("source", CONF_SOURCE_LIST)
async def test_unresponsive_server_leads_to_retry(hass, source):
    """All sources time out and are scheduled for a retry."""
    entry = _entry(source, next(iter(getParametersForSource(source)[0])))
    entry.add_to_hass(hass)

    with patch("aiohttp.ClientSession._request", _hang):
        async with asyncio.timeout(5):
            await hass.config_entries.async_setup(entry.entry_id)

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "did not respond within" in entry.reason
    await hass.config_entries.async_unload(entry.entry_id)


async def test_recovers_after_timeout(hass):
    """The retry succeeds as soon as the server responds again."""
    entry = _entry("Energy-Charts.info", "CH")
    entry.add_to_hass(hass)

    with patch.object(EnergyCharts, "_fetch_data", _hang):
        await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY

    with patch.object(EnergyCharts, "_fetch_data", return_value=_prices()):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=30))
        await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    states = hass.states.async_all("sensor")
    assert len(states) == 8
    assert all(s.state not in ("unavailable", "unknown") for s in states)


async def test_timeout_keeps_existing_data(hass):
    """A timeout during a later fetch does not discard known prices."""
    entry = _entry("Energy-Charts.info", "CH")
    entry.add_to_hass(hass)
    with patch.object(EnergyCharts, "_fetch_data", return_value=_prices()):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    source = hass.data[DOMAIN][entry.entry_id].source
    before = source.marketdata
    with patch.object(EnergyCharts, "_fetch_data", _hang):
        with pytest.raises(TimeoutError, match="did not respond"):
            await source.fetch()
    assert before and source.marketdata is before
