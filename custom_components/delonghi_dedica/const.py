"""Constants for De'Longhi Dedica."""

from __future__ import annotations

from homeassistant.const import Platform

from .parameters import PARAMS

DOMAIN = "delonghi_dedica"
PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
]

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
# Power-shape features (2026-06 redesign — see coffee_cycle_traces/README.md)
CONF_FLUSH_MAX_POWER_W = "flush_max_power_w"
CONF_HIGH_POWER_W = "high_power_w"
CONF_TRANSITION_HIGH_W = "transition_high_w"
CONF_LOW_POWER_W = "low_power_w"
CONF_SUSTAINED_HEAT_RUN_SECONDS = "sustained_heat_run_seconds"
CONF_BREW_MIN_TRANSITIONS = "brew_min_transitions"
CONF_BREW_MIN_PEAK_W = "brew_min_peak_w"
CONF_WARM_WINDOW_SECONDS = "warm_window_seconds"
# Pump detection (2026-06 — coherent 2PM feed)
CONF_PUMP_FLOOR_MIN_W = "pump_floor_min_w"
CONF_PUMP_FLOOR_MAX_W = "pump_floor_max_w"
CONF_BREW_MIN_PUMP_SECONDS = "brew_min_pump_seconds"
CONF_BREW_MIN_PUMP_CHOPS = "brew_min_pump_chops"
CONF_PUMP_I_MIN = "pump_i_min"
CONF_PUMP_I_MAX = "pump_i_max"
CONF_PUMP_PF_MIN = "pump_pf_min"
CONF_PUMP_PF_MAX = "pump_pf_max"
CONF_FLUSH_START_STROKES = "flush_start_strokes"
CONF_PUMP_WINDOW_SECONDS = "pump_window_seconds"
CONF_PREROLL_FEATURE_SECONDS = "preroll_feature_seconds"
CONF_READY_TIMEOUT_SECONDS = "ready_timeout_seconds"
CONF_GRINDER_POWER_SENSOR = "grinder_power_sensor"
CONF_GRINDER_ENERGY_SENSOR = "grinder_energy_sensor"
# The grinder sits on switch:1 of the same Shelly; these are its default Shelly
# integration sensors. Overridable via config-entry options.
DEFAULT_GRINDER_POWER_SENSOR = "sensor.kitchen_coffee_grinder_power"
DEFAULT_GRINDER_ENERGY_SENSOR = "sensor.kitchen_coffee_grinder_energy"
CONF_POWER_SWITCH = "power_switch"
CONF_PREHEAT_DELAY_SECONDS = "preheat_delay_seconds"
DEFAULT_PREHEAT_DELAY_SECONDS = 5

CONF_RESET_TODAY = "reset_today"
CONF_RESET_TOTAL = "reset_total"
CONF_ENTRY_ID = "entry_id"

SERVICE_RESET_COUNTERS = "reset_counters"
SERVICE_SET_WATER_COUNTERS = "set_water_counters"
CONF_WATER_USED_ML = "water_used_ml"
CONF_WATER_SINCE_REFILL_ML = "water_since_refill_ml"
CONF_WATER_SINCE_DESCALING_ML = "water_since_descaling_ml"
SERVICE_SET_BEAN_COUNTERS = "set_bean_counters"
CONF_BEANS_USED_G = "beans_used_g"
CONF_BEANS_REMAINING_G = "beans_remaining_g"

# Default thresholds are loaded from parameters.yaml (single source of truth, so
# the curves can be retuned without code changes). See parameters.py for details.
DEFAULT_START_THRESHOLD_W = PARAMS["start_threshold_w"]
DEFAULT_IDLE_THRESHOLD_W = PARAMS["idle_threshold_w"]
DEFAULT_START_CONFIRM_SECONDS = PARAMS["start_confirm_seconds"]
DEFAULT_IDLE_CONFIRM_SECONDS = PARAMS["idle_confirm_seconds"]
DEFAULT_COOLDOWN_SECONDS = PARAMS["cooldown_seconds"]
DEFAULT_MIN_DURATION_SECONDS = PARAMS["min_duration_seconds"]
DEFAULT_MAX_DURATION_SECONDS = PARAMS["max_duration_seconds"]
DEFAULT_MIN_ENERGY_WH = PARAMS["min_energy_wh"]
DEFAULT_MAX_ENERGY_WH = PARAMS["max_energy_wh"]
# --- legacy signature-band params (kept for back-compat; no longer drive the verdict) ---
DEFAULT_SIGNATURE_MIN_W = PARAMS["signature_min_w"]
DEFAULT_SIGNATURE_MAX_W = PARAMS["signature_max_w"]
DEFAULT_SIGNATURE_CONFIRM_SECONDS = PARAMS["signature_confirm_seconds"]
DEFAULT_MIN_SIGNATURE_SECONDS = PARAMS["min_signature_seconds"]
DEFAULT_MAX_SIGNATURE_START_SECONDS = PARAMS["max_signature_start_seconds"]

# --- power-shape features (2026-06 redesign) ---
DEFAULT_FLUSH_MAX_POWER_W = PARAMS["flush_max_power_w"]
DEFAULT_HIGH_POWER_W = PARAMS["high_power_w"]
DEFAULT_TRANSITION_HIGH_W = PARAMS["transition_high_w"]
DEFAULT_LOW_POWER_W = PARAMS["low_power_w"]
DEFAULT_SUSTAINED_HEAT_RUN_SECONDS = PARAMS["sustained_heat_run_seconds"]
DEFAULT_BREW_MIN_TRANSITIONS = PARAMS["brew_min_transitions"]
DEFAULT_BREW_MIN_PEAK_W = PARAMS["brew_min_peak_w"]
DEFAULT_WARM_WINDOW_SECONDS = PARAMS["warm_window_seconds"]

# --- pump detection (2026-06 — coherent 2PM feed) ---
DEFAULT_PUMP_FLOOR_MIN_W = PARAMS["pump_floor_min_w"]
DEFAULT_PUMP_FLOOR_MAX_W = PARAMS["pump_floor_max_w"]
DEFAULT_BREW_MIN_PUMP_SECONDS = PARAMS["brew_min_pump_seconds"]
DEFAULT_BREW_MIN_PUMP_CHOPS = PARAMS["brew_min_pump_chops"]
DEFAULT_PUMP_I_MIN = PARAMS["pump_i_min"]
DEFAULT_PUMP_I_MAX = PARAMS["pump_i_max"]
DEFAULT_PUMP_PF_MIN = PARAMS["pump_pf_min"]
DEFAULT_PUMP_PF_MAX = PARAMS["pump_pf_max"]
DEFAULT_FLUSH_START_STROKES = PARAMS["flush_start_strokes"]
DEFAULT_PUMP_WINDOW_SECONDS = PARAMS["pump_window_seconds"]
DEFAULT_PREROLL_FEATURE_SECONDS = PARAMS["preroll_feature_seconds"]
DEFAULT_READY_TIMEOUT_SECONDS = PARAMS["ready_timeout_seconds"]

ISSUE_POWER_SENSOR_NOT_FOUND = "power_sensor_not_found"
ISSUE_ENERGY_SENSOR_NOT_FOUND = "energy_sensor_not_found"
