"""Constants for Coffee Cycle."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "coffee_cycle"
PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SENSOR]

CONF_POWER_SENSOR = "power_sensor"
CONF_ENERGY_SENSOR = "energy_sensor"
CONF_START_THRESHOLD_W = "start_threshold_w"
CONF_IDLE_THRESHOLD_W = "idle_threshold_w"
CONF_START_CONFIRM_SECONDS = "start_confirm_seconds"
CONF_IDLE_CONFIRM_SECONDS = "idle_confirm_seconds"
CONF_COOLDOWN_SECONDS = "cooldown_seconds"
CONF_MIN_DURATION_SECONDS = "min_duration_seconds"
CONF_MAX_DURATION_SECONDS = "max_duration_seconds"
CONF_MIN_ENERGY_WH = "min_energy_wh"
CONF_MAX_ENERGY_WH = "max_energy_wh"
CONF_SIGNATURE_MIN_W = "signature_min_w"
CONF_SIGNATURE_MAX_W = "signature_max_w"
CONF_SIGNATURE_CONFIRM_SECONDS = "signature_confirm_seconds"
CONF_MIN_SIGNATURE_SECONDS = "min_signature_seconds"
CONF_MAX_SIGNATURE_START_SECONDS = "max_signature_start_seconds"
CONF_RESET_TODAY = "reset_today"
CONF_RESET_TOTAL = "reset_total"
CONF_ENTRY_ID = "entry_id"

SERVICE_RESET_COUNTERS = "reset_counters"

DEFAULT_START_THRESHOLD_W = 600.0
DEFAULT_IDLE_THRESHOLD_W = 25.0
DEFAULT_START_CONFIRM_SECONDS = 3.0
DEFAULT_IDLE_CONFIRM_SECONDS = 25.0
DEFAULT_COOLDOWN_SECONDS = 45.0
DEFAULT_MIN_DURATION_SECONDS = 20.0
DEFAULT_MAX_DURATION_SECONDS = 180.0
DEFAULT_MIN_ENERGY_WH = 3.0
DEFAULT_MAX_ENERGY_WH = 30.0
DEFAULT_SIGNATURE_MIN_W = 30.0
DEFAULT_SIGNATURE_MAX_W = 300.0
DEFAULT_SIGNATURE_CONFIRM_SECONDS = 2.0
DEFAULT_MIN_SIGNATURE_SECONDS = 10.0
DEFAULT_MAX_SIGNATURE_START_SECONDS = 60.0

ISSUE_POWER_SENSOR_NOT_FOUND = "power_sensor_not_found"
ISSUE_ENERGY_SENSOR_NOT_FOUND = "energy_sensor_not_found"
