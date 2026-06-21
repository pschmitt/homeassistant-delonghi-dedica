"""Base entity for De'Longhi Dedica."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .grinder import GrinderTracker
from .tracker import CoffeeCycleTracker


class CoffeeCycleEntity(Entity):
    """Base De'Longhi Dedica entity."""

    # Entity ids are slugify(device_name) + "_" + slugify(entity_name). The device
    # name must be apostrophe-free ("Delonghi", not "De'Longhi") or it slugs to
    # de_longhi_dedica_*. "De'Longhi" branding is kept via the manufacturer + logo.
    _attr_has_entity_name = True

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        self.tracker = tracker
        entry = tracker.config_entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Delonghi Dedica",
            manufacturer="De'Longhi",
            model="Dedica (power-profile detector)",
        )

    @property
    def available(self) -> bool:
        return True

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.tracker.async_add_listener(self.async_write_ha_state))


class GrinderEntity(Entity):
    """Base entity for the coffee grinder (its own device)."""

    _attr_has_entity_name = True

    def __init__(self, tracker: GrinderTracker) -> None:
        self.tracker = tracker
        entry = tracker.config_entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_grinder")},
            name="Coffee Grinder",
            manufacturer="De'Longhi",
            model="Grinder (power detector)",
        )

    @property
    def available(self) -> bool:
        return True

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.tracker.async_add_listener(self.async_write_ha_state))
