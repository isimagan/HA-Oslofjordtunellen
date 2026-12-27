"""Entities belonging to the same service."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME


class TrafficEntity(CoordinatorEntity):
    _attr_has_entity_name = True
    _attr_device_info = DeviceInfo(
        identifiers={(DOMAIN, DOMAIN)}, name=NAME, entry_type=DeviceEntryType.SERVICE
    )

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{key}"
        self._attr_translation_key = key
        self.key = key

    @property
    def suggested_object_id(self):
        return self.key
