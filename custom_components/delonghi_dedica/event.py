"""Event entity for De'Longhi Dedica.

Fires ``started`` immediately when a candidate cycle begins, then ``brewing`` the
moment a brew is confirmed mid-cycle (the pump only runs to dispense, so this is
an early positive verdict), and finally a completed-cycle event when it ends:
``brewed`` (past tense, the finished brew — distinct from in-progress
``brewing``) / ``steam`` / ``heating_up`` / ``ignored``. Steam and
heat-ups have no early signal — they are decided by the absence of pump, i.e. at
the end. The raw classification label is also in the event data as
``classification``. The clean trigger for automations without polling the sensors.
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

# Lifecycle event types. Past tense "brewed" marks the *completed* brew, distinct
# from the mid-cycle "brewing" in-progress signal. The classification label stays
# "brew" (a noun, like steam / heating_up); only the finished-cycle
# event is mapped to "brewed" for clear wording.
EVENT_TYPES = ["started", "brewing", "brewed", "steam", "heating_up", "flush", "ignored"]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    tracker: CoffeeCycleTracker = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([CycleEvent(tracker)])


class CycleEvent(CoffeeCycleEntity, EventEntity):
    """Cycle lifecycle: a ``started`` event at onset, classification at the end."""

    _attr_name = "Cycle"
    _attr_translation_key = "cycle"
    _attr_icon = "mdi:coffee-maker"
    _attr_event_types = EVENT_TYPES

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_cycle"
        self._last_started_at: datetime | None = None
        self._last_ended_at: datetime | None = None
        self._last_brewing_at: datetime | None = None

    async def async_added_to_hass(self) -> None:
        # Restore the last fired event, and baseline so we don't re-fire for a
        # cycle that started/completed before this entity loaded.
        await EventEntity.async_added_to_hass(self)
        self._last_started_at = self.tracker.started_at
        result = self.tracker.last_result
        self._last_ended_at = result.ended_at if result else None
        self.async_on_remove(self.tracker.async_add_listener(self._on_tracker_update))

    @callback
    def _on_tracker_update(self) -> None:
        # Early signal: a new candidate cycle just began.
        started_at = self.tracker.started_at
        if self.tracker.active and started_at is not None and started_at != self._last_started_at:
            self._last_started_at = started_at
            self._trigger_event(
                "started",
                {
                    "started_at": started_at.isoformat(),
                    "power_w": self.tracker.current_power_w,
                },
            )

        # Early verdict: a brew is confirmed mid-cycle the moment the pump rule is
        # met (fires once per cycle, before the final classification). Only brews
        # can be confirmed early — steam/heat-up are decided by absence of pump.
        if (
            self.tracker.active
            and self.tracker.brew_confirmed
            and started_at is not None
            and started_at != self._last_brewing_at
        ):
            self._last_brewing_at = started_at
            self._trigger_event(
                "brewing",
                {
                    "pump_run_s": round(self.tracker.pump_run_s, 1),
                    "pump_chops": self.tracker.pump_chops,
                },
            )

        # Final classification once the cycle completes. A finished brew fires as
        # "brewed" (past tense) so it reads as done, distinct from "brewing".
        result = self.tracker.last_result
        if result is not None and result.ended_at != self._last_ended_at:
            self._last_ended_at = result.ended_at
            event_type = "brewed" if result.classification == "brew" else result.classification
            self._trigger_event(
                event_type,
                {
                    "classification": result.classification,
                    "reason": result.reason,
                    "duration_s": round(result.duration_s, 1),
                    "energy_wh": round(result.energy_wh, 3)
                    if result.energy_wh is not None
                    else None,
                    "max_power_w": round(result.max_power_w),
                    "transitions": result.transitions,
                    "max_high_run_s": round(result.max_high_run_s, 1),
                    "pump_run_s": round(result.pump_run_s, 1),
                    "pump_chops": result.pump_chops,
                    # Snapshot the counters here rather than letting automations read
                    # sensor.delonghi_dedica_coffees_today/total_brews: those sensors
                    # update via their own listener in the same notify pass, and can
                    # still be stale by one when this event's state_changed listeners
                    # (e.g. an automation trigger) run before that sensor write lands.
                    "today_count": self.tracker.today_count,
                    "total_brews": self.tracker.total_brews,
                },
            )
        self.async_write_ha_state()
