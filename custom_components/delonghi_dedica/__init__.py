"""The De'Longhi Dedica integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir

from .const import (
    CONF_ENERGY_SENSOR,
    CONF_ENTRY_ID,
    CONF_POWER_SENSOR,
    CONF_RESET_TODAY,
    CONF_RESET_TOTAL,
    CONF_WATER_SINCE_DESCALING_ML,
    CONF_WATER_SINCE_REFILL_ML,
    CONF_WATER_USED_ML,
    DOMAIN,
    ISSUE_ENERGY_SENSOR_NOT_FOUND,
    ISSUE_POWER_SENSOR_NOT_FOUND,
    PLATFORMS,
    SERVICE_RESET_COUNTERS,
    SERVICE_SET_WATER_COUNTERS,
)
from .grinder import GrinderTracker
from .tracker import CoffeeCycleTracker


def _grinder_key(entry: ConfigEntry) -> str:
    return f"{entry.entry_id}_grinder"


SERVICE_RESET_COUNTERS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_ENTRY_ID): cv.string,
        vol.Optional(CONF_RESET_TODAY, default=True): cv.boolean,
        vol.Optional(CONF_RESET_TOTAL, default=False): cv.boolean,
    }
)

_WATER_ML = vol.All(vol.Coerce(float), vol.Range(min=0))
SERVICE_SET_WATER_COUNTERS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_ENTRY_ID): cv.string,
        vol.Optional(CONF_WATER_USED_ML): _WATER_ML,
        vol.Optional(CONF_WATER_SINCE_REFILL_ML): _WATER_ML,
        vol.Optional(CONF_WATER_SINCE_DESCALING_ML): _WATER_ML,
    }
)


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Set up De'Longhi Dedica services."""
    del config
    hass.data.setdefault(DOMAIN, {})

    async def async_reset_counters(call: ServiceCall) -> None:
        entry_id = call.data.get(CONF_ENTRY_ID)
        trackers = _trackers_for_service(hass, entry_id)
        for tracker in trackers:
            tracker.reset_counters(
                reset_today=call.data[CONF_RESET_TODAY],
                reset_total=call.data[CONF_RESET_TOTAL],
            )

    hass.services.async_register(
        DOMAIN,
        SERVICE_RESET_COUNTERS,
        async_reset_counters,
        schema=SERVICE_RESET_COUNTERS_SCHEMA,
    )

    async def async_set_water_counters(call: ServiceCall) -> None:
        for tracker in _trackers_for_service(hass, call.data.get(CONF_ENTRY_ID)):
            tracker.set_water_counters(
                water_used_ml=call.data.get(CONF_WATER_USED_ML),
                water_since_refill_ml=call.data.get(CONF_WATER_SINCE_REFILL_ML),
                water_since_descaling_ml=call.data.get(CONF_WATER_SINCE_DESCALING_ML),
            )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_WATER_COUNTERS,
        async_set_water_counters,
        schema=SERVICE_SET_WATER_COUNTERS_SCHEMA,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up De'Longhi Dedica from a config entry."""
    tracker = CoffeeCycleTracker(hass, entry)
    grinder = GrinderTracker(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = tracker
    hass.data[DOMAIN][_grinder_key(entry)] = grinder

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await tracker.async_start()
    await grinder.async_start()
    _async_check_sensors(hass, entry)

    entry.async_on_unload(
        entry.add_update_listener(lambda _hass, _entry: _entry.async_schedule_reload())
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload De'Longhi Dedica."""
    tracker: CoffeeCycleTracker = hass.data[DOMAIN][entry.entry_id]
    tracker.async_stop()
    grinder: GrinderTracker | None = hass.data[DOMAIN].get(_grinder_key(entry))
    if grinder is not None:
        grinder.async_stop()

    for issue in (ISSUE_POWER_SENSOR_NOT_FOUND, ISSUE_ENERGY_SENSOR_NOT_FOUND):
        ir.async_delete_issue(hass, DOMAIN, f"{entry.entry_id}_{issue}")

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        hass.data[DOMAIN].pop(_grinder_key(entry), None)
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


def _check_sensor(
    hass: HomeAssistant, entry: ConfigEntry, entity_id: str, issue_key: str, placeholder_key: str
) -> None:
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


@callback
def _trackers_for_service(hass: HomeAssistant, entry_id: str | None) -> list[CoffeeCycleTracker]:
    trackers = [
        tracker
        for tracker in hass.data.get(DOMAIN, {}).values()
        if isinstance(tracker, CoffeeCycleTracker)
    ]
    if entry_id is None:
        return trackers
    return [tracker for tracker in trackers if tracker.config_entry.entry_id == entry_id]
