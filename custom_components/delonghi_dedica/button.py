"""Buttons for De'Longhi Dedica."""

from __future__ import annotations

import asyncio

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import CONF_POWER_SWITCH, DEFAULT_PREHEAT_DELAY_SECONDS, DOMAIN
from .entity import CoffeeCycleEntity, GrinderEntity
from .grinder import GrinderTracker
from .tracker import CoffeeCycleTracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up De'Longhi Dedica buttons."""
    tracker: CoffeeCycleTracker = hass.data[DOMAIN][entry.entry_id]
    grinder: GrinderTracker = hass.data[DOMAIN][f"{entry.entry_id}_grinder"]
    async_add_entities(
        [
            ResetTodayButton(tracker),
            ForcePreheatButton(tracker),
            TankRefilledButton(tracker),
            MaintenanceButton(tracker, "descaling_completed", "Descaling completed"),
            MaintenanceButton(tracker, "descale_warning_seen", "Descale warning seen"),
            BeansRefilledButton(grinder),
        ]
    )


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


class ForcePreheatButton(CoffeeCycleEntity, ButtonEntity):
    """Power-cycle the plug to force the machine into its pre-heating cycle.

    No-op when the machine is already at temperature (tracker.ready is True).
    Otherwise: turn the plug off, wait DEFAULT_PREHEAT_DELAY_SECONDS, turn it back on.
    The button is unavailable when no power switch is configured.
    """

    _attr_icon = "mdi:coffee-maker-check"
    _attr_name = "Force preheat"
    _attr_translation_key = "force_preheat"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_force_preheat"

    @property
    def available(self) -> bool:
        return bool(self.tracker.config_entry.data.get(CONF_POWER_SWITCH))

    async def async_press(self) -> None:
        if self.tracker.ready:
            return
        power_switch = self.tracker.config_entry.data.get(CONF_POWER_SWITCH)
        if not power_switch:
            return
        await self.hass.services.async_call(
            "switch", "turn_off", {"entity_id": power_switch}, blocking=True
        )
        await asyncio.sleep(DEFAULT_PREHEAT_DELAY_SECONDS)
        await self.hass.services.async_call(
            "switch", "turn_on", {"entity_id": power_switch}, blocking=True
        )


class TankRefilledButton(CoffeeCycleEntity, ButtonEntity):
    """Mark a confirmed fill to the tank's maximum level."""

    _attr_name = "Tank refilled"
    _attr_translation_key = "tank_refilled"
    _attr_icon = "mdi:water-plus"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_tank_refilled"

    async def async_press(self) -> None:
        self.tracker.mark_tank_refilled()


class MaintenanceButton(CoffeeCycleEntity, ButtonEntity):
    """Explicit confirmation of the LED or a completed descaling program."""

    _attr_icon = "mdi:coffee-maker-check"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, tracker: CoffeeCycleTracker, key: str, name: str) -> None:
        super().__init__(tracker)
        self._key = key
        self._attr_name = name
        self._attr_translation_key = key
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_{key}"

    async def async_press(self) -> None:
        if self._key == "descaling_completed":
            self.tracker.maintenance.mark_descaled(dt_util.utcnow())
        else:
            self.tracker.maintenance.mark_warning(dt_util.utcnow())
        self.tracker._async_notify()


class BeansRefilledButton(GrinderEntity, ButtonEntity):
    """Mark a confirmed full bean hopper."""

    _attr_name = "Beans refilled"
    _attr_translation_key = "beans_refilled"
    _attr_icon = "mdi:seed-plus-outline"

    def __init__(self, tracker: GrinderTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_grinder_beans_refilled"

    async def async_press(self) -> None:
        self.tracker.mark_beans_refilled()
