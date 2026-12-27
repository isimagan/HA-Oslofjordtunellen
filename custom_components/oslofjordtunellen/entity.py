"""Entities belonging to the same service."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME


class TrafficEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, DOMAIN)},
            name=NAME,
            entry_type=DeviceEntryType.SERVICE,
            model="E134 Gullhaug–Månakrysset",
            manufacturer="isimagan",
            sw_version=coordinator.integration_version,
            configuration_url="https://www.vegvesen.no/trafikk/",
        )
        self._attr_unique_id = f"{DOMAIN}_{key}"
        self._attr_translation_key = key
        self.key = key

    @property
    def suggested_object_id(self):
        return self.key
