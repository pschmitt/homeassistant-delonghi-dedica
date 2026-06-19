"""The Coffee Cycle integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import (
    CONF_ENERGY_SENSOR,
    CONF_POWER_SENSOR,
    DOMAIN,
    ISSUE_ENERGY_SENSOR_NOT_FOUND,
    ISSUE_POWER_SENSOR_NOT_FOUND,
    PLATFORMS,
)
from .tracker import CoffeeCycleTracker


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Coffee Cycle from a config entry."""
    tracker = CoffeeCycleTracker(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = tracker

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await tracker.async_start()
    _async_check_sensors(hass, entry)

    entry.async_on_unload(entry.add_update_listener(lambda _hass, _entry: _entry.async_schedule_reload()))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload Coffee Cycle."""
    tracker: CoffeeCycleTracker = hass.data[DOMAIN][entry.entry_id]
    tracker.async_stop()

    for issue in (ISSUE_POWER_SENSOR_NOT_FOUND, ISSUE_ENERGY_SENSOR_NOT_FOUND):
        ir.async_delete_issue(hass, DOMAIN, f"{entry.entry_id}_{issue}")

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


def _async_check_sensors(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Create repair issues for missing sensors."""
    _check_sensor(
        hass,
        entry,
        entry.data[CONF_POWER_SENSOR],
        ISSUE_POWER_SENSOR_NOT_FOUND,
        "power_sensor",
    )
    energy_sensor = entry.data.get(CONF_ENERGY_SENSOR)
    if energy_sensor:
        _check_sensor(
            hass,
            entry,
            energy_sensor,
            ISSUE_ENERGY_SENSOR_NOT_FOUND,
            "energy_sensor",
        )


def _check_sensor(hass: HomeAssistant, entry: ConfigEntry, entity_id: str, issue_key: str, placeholder_key: str) -> None:
    issue_id = f"{entry.entry_id}_{issue_key}"
    if hass.states.get(entity_id) is None:
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=True,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=issue_key,
            translation_placeholders={placeholder_key: entity_id},
            data={"entry_id": entry.entry_id},
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
