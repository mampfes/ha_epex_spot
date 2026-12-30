#!/usr/bin/env python3

import aiohttp
import asyncio

from .EPEXSpot import EpexPredictor
from .const import (
    UOM_EUR_PER_KWH,
    EPEX_PREDICTOR_PUBLIC_URL,
)


async def main():
    async with aiohttp.ClientSession() as session:
        durations = [15, 60]
        for duration in durations:
            service = EpexPredictor.EpexPredictor(
                market_area="DE",
                duration=duration,
                url=EPEX_PREDICTOR_PUBLIC_URL,
                session=session,
            )
            print(f"Market areas: {service.MARKET_AREAS}")

            await service.fetch()
            print(f"count = {len(service.marketdata)}")
            print(f"known_until = {service.known_until}")
            for e in service.marketdata[:10]:
                print(
                    f"{e.start_time}: {e.market_price_per_kwh} "
                    f"{UOM_EUR_PER_KWH} (knownUntil: {e.known_until})"
                )


asyncio.run(main())
