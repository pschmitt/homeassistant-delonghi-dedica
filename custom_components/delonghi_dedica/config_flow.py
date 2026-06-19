"""Config flow for De'Longhi Dedica."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)

from .const import (
    CONF_COOLDOWN_SECONDS,
    CONF_ENERGY_SENSOR,
    CONF_IDLE_CONFIRM_SECONDS,
    CONF_IDLE_THRESHOLD_W,
    CONF_MAX_DURATION_SECONDS,
    CONF_MAX_ENERGY_WH,
    CONF_MAX_SIGNATURE_START_SECONDS,
    CONF_MIN_DURATION_SECONDS,
    CONF_MIN_ENERGY_WH,
    CONF_MIN_SIGNATURE_SECONDS,
    CONF_POWER_SENSOR,
    CONF_SIGNATURE_CONFIRM_SECONDS,
    CONF_SIGNATURE_MAX_W,
    CONF_SIGNATURE_MIN_W,
    CONF_START_CONFIRM_SECONDS,
    CONF_START_THRESHOLD_W,
    DEFAULT_COOLDOWN_SECONDS,
    DEFAULT_IDLE_CONFIRM_SECONDS,
    DEFAULT_IDLE_THRESHOLD_W,
    DEFAULT_MAX_DURATION_SECONDS,
    DEFAULT_MAX_ENERGY_WH,
    DEFAULT_MAX_SIGNATURE_START_SECONDS,
    DEFAULT_MIN_DURATION_SECONDS,
    DEFAULT_MIN_ENERGY_WH,
    DEFAULT_MIN_SIGNATURE_SECONDS,
    DEFAULT_SIGNATURE_CONFIRM_SECONDS,
    DEFAULT_SIGNATURE_MAX_W,
    DEFAULT_SIGNATURE_MIN_W,
    DEFAULT_START_CONFIRM_SECONDS,
    DEFAULT_START_THRESHOLD_W,
    DOMAIN,
)


def _sensor_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    """Return config schema for source sensors."""
    d = defaults or {}
    return vol.Schema(
        {
            vol.Required(CONF_POWER_SENSOR, default=d.get(CONF_POWER_SENSOR)): EntitySelector(
                EntitySelectorConfig(domain="sensor")
            ),
            vol.Optional(CONF_ENERGY_SENSOR, default=d.get(CONF_ENERGY_SENSOR)): EntitySelector(
                EntitySelectorConfig(domain="sensor")
            ),
        }
    )


def _num(default: float, minimum: float, maximum: float, unit: str) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=1,
            mode=NumberSelectorMode.BOX,
            unit_of_measurement=unit,
        )
    )


def _options_schema(options: dict[str, Any]) -> vol.Schema:
    """Return options schema."""
    return vol.Schema(
        {
            vol.Required(CONF_START_THRESHOLD_W, default=options.get(CONF_START_THRESHOLD_W, DEFAULT_START_THRESHOLD_W)): _num(DEFAULT_START_THRESHOLD_W, 1, 5000, "W"),
            vol.Required(CONF_IDLE_THRESHOLD_W, default=options.get(CONF_IDLE_THRESHOLD_W, DEFAULT_IDLE_THRESHOLD_W)): _num(DEFAULT_IDLE_THRESHOLD_W, 0, 500, "W"),
            vol.Required(CONF_START_CONFIRM_SECONDS, default=options.get(CONF_START_CONFIRM_SECONDS, DEFAULT_START_CONFIRM_SECONDS)): _num(DEFAULT_START_CONFIRM_SECONDS, 0, 60, "s"),
            vol.Required(CONF_IDLE_CONFIRM_SECONDS, default=options.get(CONF_IDLE_CONFIRM_SECONDS, DEFAULT_IDLE_CONFIRM_SECONDS)): _num(DEFAULT_IDLE_CONFIRM_SECONDS, 1, 300, "s"),
            vol.Required(CONF_COOLDOWN_SECONDS, default=options.get(CONF_COOLDOWN_SECONDS, DEFAULT_COOLDOWN_SECONDS)): _num(DEFAULT_COOLDOWN_SECONDS, 0, 600, "s"),
            vol.Required(CONF_MIN_DURATION_SECONDS, default=options.get(CONF_MIN_DURATION_SECONDS, DEFAULT_MIN_DURATION_SECONDS)): _num(DEFAULT_MIN_DURATION_SECONDS, 1, 600, "s"),
            vol.Required(CONF_MAX_DURATION_SECONDS, default=options.get(CONF_MAX_DURATION_SECONDS, DEFAULT_MAX_DURATION_SECONDS)): _num(DEFAULT_MAX_DURATION_SECONDS, 1, 3600, "s"),
            vol.Required(CONF_MIN_ENERGY_WH, default=options.get(CONF_MIN_ENERGY_WH, DEFAULT_MIN_ENERGY_WH)): _num(DEFAULT_MIN_ENERGY_WH, 0, 1000, "Wh"),
            vol.Required(CONF_MAX_ENERGY_WH, default=options.get(CONF_MAX_ENERGY_WH, DEFAULT_MAX_ENERGY_WH)): _num(DEFAULT_MAX_ENERGY_WH, 0, 5000, "Wh"),
            vol.Required(CONF_SIGNATURE_MIN_W, default=options.get(CONF_SIGNATURE_MIN_W, DEFAULT_SIGNATURE_MIN_W)): _num(DEFAULT_SIGNATURE_MIN_W, 0, 2000, "W"),
            vol.Required(CONF_SIGNATURE_MAX_W, default=options.get(CONF_SIGNATURE_MAX_W, DEFAULT_SIGNATURE_MAX_W)): _num(DEFAULT_SIGNATURE_MAX_W, 0, 5000, "W"),
            vol.Required(CONF_SIGNATURE_CONFIRM_SECONDS, default=options.get(CONF_SIGNATURE_CONFIRM_SECONDS, DEFAULT_SIGNATURE_CONFIRM_SECONDS)): _num(DEFAULT_SIGNATURE_CONFIRM_SECONDS, 0, 60, "s"),
            vol.Required(CONF_MIN_SIGNATURE_SECONDS, default=options.get(CONF_MIN_SIGNATURE_SECONDS, DEFAULT_MIN_SIGNATURE_SECONDS)): _num(DEFAULT_MIN_SIGNATURE_SECONDS, 0, 300, "s"),
            vol.Required(CONF_MAX_SIGNATURE_START_SECONDS, default=options.get(CONF_MAX_SIGNATURE_START_SECONDS, DEFAULT_MAX_SIGNATURE_START_SECONDS)): _num(DEFAULT_MAX_SIGNATURE_START_SECONDS, 0, 600, "s"),
        }
    )


class CoffeeCycleConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for De'Longhi Dedica."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> CoffeeCycleOptionsFlow:
        return CoffeeCycleOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            power_sensor = user_input[CONF_POWER_SENSOR]
            await self.async_set_unique_id(power_sensor)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title="De'Longhi Dedica",
                data=user_input,
                options=_default_options(),
            )
        return self.async_show_form(step_id="user", data_schema=_sensor_schema(), errors=errors)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_reload_and_abort(entry, data=user_input)
        return self.async_show_form(step_id="reconfigure", data_schema=_sensor_schema(entry.data))


class CoffeeCycleOptionsFlow(OptionsFlow):
    """Handle options for De'Longhi Dedica."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(step_id="init", data_schema=_options_schema(self.config_entry.options))


def _default_options() -> dict[str, float]:
    """Return default detection options."""
    return {
        CONF_START_THRESHOLD_W: DEFAULT_START_THRESHOLD_W,
        CONF_IDLE_THRESHOLD_W: DEFAULT_IDLE_THRESHOLD_W,
        CONF_START_CONFIRM_SECONDS: DEFAULT_START_CONFIRM_SECONDS,
        CONF_IDLE_CONFIRM_SECONDS: DEFAULT_IDLE_CONFIRM_SECONDS,
        CONF_COOLDOWN_SECONDS: DEFAULT_COOLDOWN_SECONDS,
        CONF_MIN_DURATION_SECONDS: DEFAULT_MIN_DURATION_SECONDS,
        CONF_MAX_DURATION_SECONDS: DEFAULT_MAX_DURATION_SECONDS,
        CONF_MIN_ENERGY_WH: DEFAULT_MIN_ENERGY_WH,
        CONF_MAX_ENERGY_WH: DEFAULT_MAX_ENERGY_WH,
        CONF_SIGNATURE_MIN_W: DEFAULT_SIGNATURE_MIN_W,
        CONF_SIGNATURE_MAX_W: DEFAULT_SIGNATURE_MAX_W,
        CONF_SIGNATURE_CONFIRM_SECONDS: DEFAULT_SIGNATURE_CONFIRM_SECONDS,
        CONF_MIN_SIGNATURE_SECONDS: DEFAULT_MIN_SIGNATURE_SECONDS,
        CONF_MAX_SIGNATURE_START_SECONDS: DEFAULT_MAX_SIGNATURE_START_SECONDS,
    }
