"""Repair flows for Coffee Cycle."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult


class ReconfigureRepairFlow(RepairsFlow):
    """Prompt user to reconfigure a broken Coffee Cycle entry."""

    async def async_step_init(self, user_input: dict | None = None) -> FlowResult:
        return await self.async_step_confirm(user_input)

    async def async_step_confirm(self, user_input: dict | None = None) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data={})
        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}))


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict | None,
) -> RepairsFlow:
    """Return repair flow."""
    del hass, issue_id, data
    return ReconfigureRepairFlow()
