"""Overall passability."""

from typing import ClassVar

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity

from .const import COLORS
from .entity import TrafficEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Status(entry.runtime_data, "status")])


class Status(TrafficEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options: ClassVar[list[str]] = list(COLORS)
    _attr_icon = "mdi:circle"

    @property
    def available(self):
        return super().available and self.coordinator.data.status is not None

    @property
    def native_value(self):
        return self.coordinator.data.status if self.available else None

    @property
    def extra_state_attributes(self):
        return {"color": COLORS[self.native_value] if self.available else "#9E9E9E"}
