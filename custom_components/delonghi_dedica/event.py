"""Event entity for De'Longhi Dedica.

Fires once per completed cycle, with the classification as the event type — the
clean way to trigger automations ("a coffee was brewed") without polling the
last-classification sensor.
"""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.event import EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import CoffeeCycleEntity
from .tracker import CoffeeCycleTracker

EVENT_TYPES = ["brew", "steam_or_hot_water", "ignored"]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    tracker: CoffeeCycleTracker = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([CycleEvent(tracker)])


class CycleEvent(CoffeeCycleEntity, EventEntity):
    """A completed cycle, typed by its classification."""

    _attr_name = "De'Longhi Dedica cycle"
    _attr_translation_key = "cycle"
    _attr_icon = "mdi:coffee-maker"
    _attr_event_types = EVENT_TYPES

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_cycle"
        self._attr_suggested_object_id = "delonghi_dedica_cycle"
        self._last_ended_at: datetime | None = None

    async def async_added_to_hass(self) -> None:
        # Restore the last fired event, and baseline on the current result so we
        # don't re-fire for a cycle that completed before this entity loaded.
        await EventEntity.async_added_to_hass(self)
        result = self.tracker.last_result
        self._last_ended_at = result.ended_at if result else None
        self.async_on_remove(self.tracker.async_add_listener(self._on_tracker_update))

    @callback
    def _on_tracker_update(self) -> None:
        result = self.tracker.last_result
        if result is not None and result.ended_at != self._last_ended_at:
            self._last_ended_at = result.ended_at
            self._trigger_event(
                result.classification,
                {
                    "reason": result.reason,
                    "duration_s": round(result.duration_s, 1),
                    "energy_wh": round(result.energy_wh, 3) if result.energy_wh is not None else None,
                    "max_power_w": round(result.max_power_w),
                    "transitions": result.transitions,
                    "max_high_run_s": round(result.max_high_run_s, 1),
                },
            )
        self.async_write_ha_state()
