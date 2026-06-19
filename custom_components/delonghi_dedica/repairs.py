"""Repair flows for De'Longhi Dedica."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig

from .const import CONF_ENERGY_SENSOR, CONF_POWER_SENSOR


class ReconfigureRepairFlow(RepairsFlow):
    """Prompt user to reconfigure a broken De'Longhi Dedica entry."""

    def __init__(self, hass: HomeAssistant, data: dict | None) -> None:
        self.hass = hass
        self._data = data or {}

    async def async_step_init(self, user_input: dict | None = None) -> FlowResult:
        return await self.async_step_reconfigure(user_input)

    async def async_step_reconfigure(self, user_input: dict | None = None) -> FlowResult:
        entry_id = self._data.get("entry_id")
        entry = self.hass.config_entries.async_get_entry(str(entry_id)) if entry_id else None
        if entry is None:
            return self.async_abort(reason="entry_not_found")
        if user_input is not None:
            self.hass.config_entries.async_update_entry(entry, data=user_input)
            await self.hass.config_entries.async_reload(entry.entry_id)
            return self.async_create_entry(title="", data={})
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_repair_schema(entry.data),
        )


def _repair_schema(defaults: dict) -> vol.Schema:
    """Return sensor replacement schema for repairs."""
    return vol.Schema(
        {
            vol.Required(CONF_POWER_SENSOR, default=defaults.get(CONF_POWER_SENSOR)): EntitySelector(
                EntitySelectorConfig(domain="sensor")
            ),
            vol.Optional(CONF_ENERGY_SENSOR, default=defaults.get(CONF_ENERGY_SENSOR)): EntitySelector(
                EntitySelectorConfig(domain="sensor")
            ),
        }
    )


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict | None,
) -> RepairsFlow:
    """Return repair flow."""
    del issue_id
    return ReconfigureRepairFlow(hass, data)
