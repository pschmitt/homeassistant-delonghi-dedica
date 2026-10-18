"""Switch for De'Longhi Dedica."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .entity import CoffeeCycleEntity
from .tracker import CoffeeCycleTracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    tracker: CoffeeCycleTracker = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([DebugRecordingSwitch(tracker), DescalingRecordingSwitch(tracker)])


class DebugRecordingSwitch(CoffeeCycleEntity, RestoreEntity, SwitchEntity):
    """Toggle full per-cycle power-trace recording (for tuning misclassifications).

    When on, each completed cycle's full power curve (incl. the pre-start onset)
    is written to ``<config>/delonghi_dedica_traces/`` for offline analysis.
    """

    _attr_name = "Debug recording"
    _attr_translation_key = "debug_recording"
    _attr_icon = "mdi:record-rec"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_debug_recording"

    async def async_added_to_hass(self) -> None:
        last_state = await self.async_get_last_state()
        if last_state is not None:
            self.tracker.debug_recording = last_state.state == "on"
        await super().async_added_to_hass()

    @property
    def is_on(self) -> bool:
        return self.tracker.debug_recording

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.tracker.debug_recording = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.tracker.debug_recording = False
        self.async_write_ha_state()


class DescalingRecordingSwitch(CoffeeCycleEntity, SwitchEntity):
    """Manually label and capture the upcoming descale for detector calibration."""

    _attr_name = "Descaling recording"
    _attr_translation_key = "descaling_recording"
    _attr_icon = "mdi:record-rec"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_descaling_recording"

    @property
    def is_on(self) -> bool:
        return self.tracker.descaling_recording

    async def async_turn_on(self, **kwargs: Any) -> None:
        if not self.tracker.descaling_recording:
            self.tracker._maintenance_samples.clear()
        self.tracker.descaling_recording = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.tracker.descaling_recording:
            self.tracker.save_descaling_trace(manual=True)
        self.tracker.descaling_recording = False
        self.async_write_ha_state()
