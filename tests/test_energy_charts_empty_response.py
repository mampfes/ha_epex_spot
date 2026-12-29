"""Test the handling of empty responses of Energy-Charts.

Run with: python -m pytest tests -o asyncio_mode=auto
"""

import logging
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.epex_spot import EpexSpotDataUpdateCoordinator
from custom_components.epex_spot.const import CONFIG_VERSION, DOMAIN
from custom_components.epex_spot.EPEXSpot.EnergyCharts import EnergyCharts

EMPTY = {"unix_seconds": [], "price": []}
PRICES = {
    "unix_seconds": [1767225600 + i * 900 for i in range(8)],
    "price": [10.0] * 8,
    "unit": "EUR/MWh",
}


async def test_empty_response_keeps_existing_prices():
    """An empty response is an error, but known prices are kept."""
    source = EnergyCharts("CH", 60, None)
    with patch.object(EnergyCharts, "_fetch_data", return_value=PRICES):
        await source.fetch()
    before = source.marketdata
    with patch.object(EnergyCharts, "_fetch_data", return_value=EMPTY):
        with pytest.raises(UpdateFailed):
            await source.fetch()
    assert len(before) == 2
    assert source.marketdata is before


async def test_empty_response_during_setup_leads_to_retry(
    hass, enable_custom_integrations
):
    """The setup is retried if there are no prices yet."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=CONFIG_VERSION,
        unique_id="test",
        data={"source": "Energy-Charts.info", "market_area": "CH"},
        options={"duration": 60},
    )
    entry.add_to_hass(hass)
    with patch.object(EnergyCharts, "_fetch_data", return_value=EMPTY):
        await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.reason == "Energy-Charts API returned empty data"


async def test_failed_fetch_is_logged_once(hass, caplog):
    """Log once when the API is unavailable and once when it is back."""
    caplog.set_level(logging.INFO)
    source = Mock(fetch=AsyncMock(side_effect=UpdateFailed("no data")))
    source.name = "Test API"
    coordinator = EpexSpotDataUpdateCoordinator(hass, source=source)

    with patch("custom_components.epex_spot.asyncio.sleep"):
        for _ in range(4):
            await coordinator.fetch_source()
        assert caplog.text.count("Fetching prices from Test API failed") == 1

        source.fetch.side_effect = None
        for _ in range(2):
            await coordinator.fetch_source()
        assert caplog.text.count("Fetching prices from Test API works again") == 1
