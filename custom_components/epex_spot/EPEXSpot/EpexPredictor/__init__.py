"""EpexPredictor API Client."""

from datetime import datetime
import logging
from typing import List

import aiohttp

from ...common import Marketprice
from ...const import UOM_EUR_PER_KWH, EPEX_PREDICTOR_MARKET_AREAS

_LOGGER = logging.getLogger(__name__)


class EpexPredictor:
    """Client for EpexPredictor forecast API."""

    SUPPORTED_DURATIONS = (15, 60)

    MARKET_AREAS = EPEX_PREDICTOR_MARKET_AREAS

    def __init__(
        self,
        market_area: str,
        duration: int,
        url: str,
        session: aiohttp.ClientSession,
        surcharge: float = 0.0,
        tax: float = 0.0,
    ):
        self._session = session
        self._market_area = market_area
        self._duration = duration
        self._url = url.rstrip("/")
        self._surcharge = surcharge
        self._tax = tax
        self._marketdata: List[Marketprice] = []
        self._known_until: datetime | None = None

    @property
    def name(self):
        return "EpexPredictor"

    @property
    def market_area(self):
        return self._market_area

    @property
    def duration(self):
        return self._duration

    @property
    def currency(self):
        return "EUR"

    @property
    def marketdata(self):
        return self._marketdata

    @property
    def known_until(self):
        return self._known_until

    async def fetch(self):
        """Fetch forecast data from EpexPredictor server."""
        data = await self._fetch_data()
        self._known_until = self._parse_known_until(data)
        self._marketdata = self._extract_marketdata(data)

    async def _fetch_data(self):
        params = {
            "region": self._market_area,
            "surcharge": self._surcharge,
            "taxPercent": self._tax,
            "unit": "EUR_PER_KWH",
            "hours": 120,
        }
        async with self._session.get(
            f"{self._url}/prices", params=params
        ) as resp:
            resp.raise_for_status()
            return await resp.json()

    def _parse_known_until(self, data) -> datetime | None:
        known_until_str = data.get("knownUntil")
        if known_until_str is not None:
            return datetime.fromisoformat(known_until_str)
        return None

    def _extract_marketdata(self, data) -> List[Marketprice]:
        entries: List[Marketprice] = []
        for entry in data.get("prices", []):
            start_time = datetime.fromisoformat(entry["startsAt"])
            price = round(float(entry["total"]), 6)
            entries.append(
                Marketprice(
                    start_time=start_time,
                    duration=self._duration,
                    price=price,
                    unit=UOM_EUR_PER_KWH,
                    known_until=self._known_until,
                )
            )
        return entries
