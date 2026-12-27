"""Poll Statens vegvesen once for all entities."""

import asyncio
import logging
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from aiohttp import ClientError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN
from .schedule import planned_events
from .traffic import Snapshot, evaluate

URL = "https://ogckart-sn1.atlas.vegvesen.no/datex_3_1/ows"
PARAMS = {
    "service": "WFS",
    "version": "1.0.0",
    "request": "GetFeature",
    "typeName": "datex_3_1:Situation",
    "outputFormat": "application/json",
    "cql_filter": "BBOX(geometry,10.48,59.62,10.69,59.72,'EPSG:4326')",
}


class TrafficCoordinator(DataUpdateCoordinator[Snapshot]):
    integration_version: str

    def __init__(self, hass, entry):
        super().__init__(
            hass,
            logging.getLogger(__name__),
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(minutes=1),
            always_update=False,
        )

    async def _async_update_data(self):
        try:
            async with (
                asyncio.timeout(20),
                async_get_clientsession(self.hass).get(URL, params=PARAMS) as response,
            ):
                response.raise_for_status()
                payload = await response.json(content_type=None)
            return await self.hass.async_add_executor_job(
                _parse, payload, datetime.now(UTC)
            )
        except (
            ClientError,
            TimeoutError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
        ) as err:
            raise UpdateFailed(f"Could not read traffic data: {err}") from err


def _parse(payload, now):
    live = evaluate(payload, now)
    try:
        return replace(live, events=planned_events(payload, now))
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as err:
        # An unsupported future schedule must not hide current road information.
        logging.getLogger(__name__).warning("Cannot read the traffic calendar: %s", err)
        return replace(live, events=None)
