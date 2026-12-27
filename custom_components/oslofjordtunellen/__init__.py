"""Oslofjordtunellen traffic information."""

from homeassistant.const import Platform

from .coordinator import TrafficCoordinator

PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR)


async def async_setup_entry(hass, entry):
    """Keep one shared snapshot for all entities."""
    entry.runtime_data = coordinator = TrafficCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
