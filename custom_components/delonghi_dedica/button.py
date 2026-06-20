"""Buttons for De'Longhi Dedica."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import CoffeeCycleEntity
from .tracker import CoffeeCycleTracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up De'Longhi Dedica buttons."""
    tracker: CoffeeCycleTracker = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([ResetTodayButton(tracker)])


class ResetTodayButton(CoffeeCycleEntity, ButtonEntity):
    """Reset today's brew counter."""

    _attr_icon = "mdi:counter"
    _attr_name = "Reset today count"
    _attr_translation_key = "reset_today"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_reset_today"

    async def async_press(self) -> None:
        """Reset today's brew counter."""
        self.tracker.reset_counters(reset_today=True, reset_total=False)
