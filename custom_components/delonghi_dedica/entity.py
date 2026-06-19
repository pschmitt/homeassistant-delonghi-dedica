"""Base entity for De'Longhi Dedica."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .tracker import CoffeeCycleTracker


class CoffeeCycleEntity(Entity):
    """Base De'Longhi Dedica entity."""

    # Explicit names + suggested_object_id give clean ``delonghi_dedica_*`` entity
    # ids; has_entity_name would instead derive ids from the device-name slug
    # ("De'Longhi Dedica" -> de_longhi_dedica) and ignore suggested_object_id.
    _attr_has_entity_name = False

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        self.tracker = tracker
        entry = tracker.config_entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="De'Longhi Dedica",
            model="Power profile detector",
        )

    @property
    def available(self) -> bool:
        return True

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.tracker.async_add_listener(self.async_write_ha_state))
