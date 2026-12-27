"""Active roadworks and incidents."""

from homeassistant.components.binary_sensor import BinarySensorEntity

from .entity import TrafficEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [Flag(entry.runtime_data, key) for key in ("roadworks", "traffic_incident")]
    )


class Flag(TrafficEntity, BinarySensorEntity):
    @property
    def icon(self):
        return "mdi:road-variant" if self.key == "roadworks" else "mdi:car-emergency"

    @property
    def is_on(self):
        return getattr(self.coordinator.data, self.key) if self.available else None
