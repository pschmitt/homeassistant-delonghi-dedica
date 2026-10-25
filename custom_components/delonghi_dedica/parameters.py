"""Load tunable detection parameters from ``parameters.yaml``.

Single source of truth for the detector's default thresholds, so the curves can
be retuned by editing YAML (+ restarting Home Assistant) without touching code.
Per-config-entry overrides from the Options flow still take precedence at runtime.

Values fall back to ``_FALLBACK`` if the file is missing or a key is absent, so
the integration always loads even with a broken/edited YAML.
"""

from __future__ import annotations

import logging
from pathlib import Path

import yaml

_LOGGER = logging.getLogger(__name__)
_PATH = Path(__file__).parent / "parameters.yaml"

# Built-in defaults — must stay in sync with parameters.yaml (this is the safety
# net used if the YAML can't be read).
_FALLBACK: dict[str, float | int] = {
    "tank_capacity_ml": 1000.0,
    "brew_water_ml_per_second": 1.55,
    "low_water_threshold_ml": 150.0,
    "flush_water_ml_per_second": 6.0,
    "steam_water_ml_per_second": 0.5,
    "descaling_window_seconds": 900.0,
    "descaling_min_span_seconds": 180.0,
    "descaling_min_bursts": 8,
    "descaling_min_pump_seconds": 30.0,
    "descaling_idle_seconds": 180.0,
    # candidate detection
    "start_threshold_w": 150.0,
    "idle_threshold_w": 25.0,
    "start_confirm_seconds": 3.0,
    "idle_confirm_seconds": 6.0,
    "cooldown_seconds": 5.0,
    "min_duration_seconds": 10.0,
    "max_duration_seconds": 180.0,
    "min_energy_wh": 0.8,
    "max_energy_wh": 30.0,
    # power-shape classification
    "flush_max_power_w": 400.0,
    "high_power_w": 1000.0,
    "transition_high_w": 800.0,
    "low_power_w": 100.0,
    "sustained_heat_run_seconds": 6.0,
    "brew_min_transitions": 4,
    "brew_min_peak_w": 800.0,
    "warm_window_seconds": 900.0,
    # pump detection (2026-06 — coherent 2PM feed)
    "pump_floor_min_w": 10.0,
    "pump_floor_max_w": 150.0,
    "brew_min_pump_seconds": 2.0,
    "brew_min_pump_chops": 2,
    "pump_i_min": 0.20,
    "pump_i_max": 0.45,
    "pump_pf_min": 0.50,
    "pump_pf_max": 0.72,
    "flush_start_strokes": 3,
    "pump_window_seconds": 4.0,
    "preroll_feature_seconds": 20.0,
    "ready_timeout_seconds": 1800.0,
    # grinder run detection (switch:1; a grind draws ~130 W, idle 0 W)
    "grind_start_w": 50.0,
    "grind_idle_w": 10.0,
    "grind_start_confirm_seconds": 1.0,
    "grind_idle_confirm_seconds": 3.0,
    "grind_min_duration_seconds": 0.5,
    "grind_beans_g_per_second": 1.0,
    "bean_hopper_capacity_g": 350.0,
    "low_beans_threshold_g": 50.0,
    # legacy signature band
    "signature_min_w": 30.0,
    "signature_max_w": 300.0,
    "signature_confirm_seconds": 2.0,
    "min_signature_seconds": 10.0,
    "max_signature_start_seconds": 60.0,
}


def load_parameters() -> dict[str, float | int]:
    """Return tunables from parameters.yaml merged over the built-in defaults."""
    params = dict(_FALLBACK)
    try:
        data = yaml.safe_load(_PATH.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as err:  # pragma: no cover - defensive
        _LOGGER.warning(
            "De'Longhi Dedica: could not read %s (%s); using built-in defaults",
            _PATH.name,
            err,
        )
        return params
    if isinstance(data, dict):
        # Only accept known keys; ignore typos/extra keys rather than crash.
        params.update({k: v for k, v in data.items() if k in _FALLBACK})
    return params


# Loaded once at import. Small bundled file; safe to read here.
PARAMS: dict[str, float | int] = load_parameters()
