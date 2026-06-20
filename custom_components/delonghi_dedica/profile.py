"""Pure De'Longhi Dedica profile classification.

Power-shape + warm/cold context (2026-06, see docs/power-traces/).

Key insight: once the machine is WARM (recently used), a candidate that engages
the heater can't be a warm-up — so any heater-engaged cycle within shot-duration
bounds is a brew (single or double, told apart by energy in the tracker). Trying
to prove "brew" from power *shape* (plateau vs choppy) fails because a single is
just a shorter/weaker brew. Shape is only needed on a COLD machine, to tell a
warm-up plateau from a brew.

- flush / hot water: the heating element never fires -> low peak power (~35 W).
- COLD machine: a sustained >1 kW plateau is the warm-up; a choppy heater-engaged
  cycle is a brew.
- WARM machine: heater engaged + bounded duration -> brew; too long -> steam.

Caveat: warm STEAM is power-indistinguishable from a warm brew and may be counted
as a brew. Long plateaus (> max brew duration) are treated as steam.
"""

from __future__ import annotations

from .models import Thresholds


def classify_cycle(
    thresholds: Thresholds,
    *,
    duration_s: float,
    energy_wh: float | None,
    max_power_w: float,
    transitions: int,
    max_high_run_s: float,
    idle_before_s: float | None,
) -> tuple[str, str]:
    """Classify a completed candidate from its power shape + warm/cold context."""
    # Flush / hot water: the heating element never really engages (flat low power).
    if max_power_w < thresholds.flush_max_power_w:
        return "steam_or_hot_water", "no_heater"

    over_energy = energy_wh is not None and energy_wh > thresholds.max_energy_wh

    # Warm = the machine was used recently (short idle before this cycle). Unknown
    # idle (first cycle) is treated as cold, the safe default for a warm-up.
    warm = idle_before_s is not None and idle_before_s < thresholds.warm_window_seconds

    if warm:
        # Not a warm-up. A heater-engaged cycle in shot-duration bounds is a brew;
        # a very long one is steam / hot water.
        if duration_s > thresholds.max_duration_seconds:
            return "steam_or_hot_water", "plateau_too_long"
        if duration_s < thresholds.min_duration_seconds:
            return "ignored", "too_short"
        if max_power_w < thresholds.brew_min_peak_w:
            return "steam_or_hot_water", "no_brew_signature"
        if over_energy:
            return "steam_or_hot_water", "energy_too_high"
        return "brew", "warm_brew"

    # Cold machine: a sustained >1 kW plateau is the warm-up.
    if max_high_run_s >= thresholds.sustained_heat_run_seconds:
        return "steam_or_hot_water", "sustained_heating"
    # Cold but choppy: a brew before the machine is fully warm.
    if duration_s < thresholds.min_duration_seconds:
        return "ignored", "too_short"
    if duration_s > thresholds.max_duration_seconds:
        return "ignored", "too_long"
    if transitions >= thresholds.brew_min_transitions and max_power_w >= thresholds.brew_min_peak_w:
        if over_energy:
            return "steam_or_hot_water", "energy_too_high"
        return "brew", "matched_profile"
    return "steam_or_hot_water", "no_brew_signature"
