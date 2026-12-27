"""Oslofjordtunellen traffic information."""

from homeassistant.const import Platform
from homeassistant.loader import async_get_integration

from .const import DOMAIN
from .coordinator import TrafficCoordinator

PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.CALENDAR)


async def async_setup_entry(hass, entry):
    """Keep one shared snapshot for all entities."""
    entry.runtime_data = coordinator = TrafficCoordinator(hass, entry)
    coordinator.integration_version = str(
        (await async_get_integration(hass, DOMAIN)).version
    )
    # Register the device even if WFS is down. CoordinatorEntity reports
    # unavailable and keeps polling until the first successful refresh.
    await coordinator.async_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
