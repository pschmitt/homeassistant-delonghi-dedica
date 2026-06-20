"""Pure De'Longhi Dedica profile classification.

Power-shape model (2026-06, see docs/power-traces/). The old 30-300 W "extraction
signature band" was unreliable: pump and heater run together so brew power lands
389-1410 W (never in-band), while a heat-up's transients alias into the band.

What separates the cycles (1 Hz power):

- flush / hot water: the heating element never fires -> low peak power (~35 W flat).
- brew, short/warm: the pump chops the heater -> many high<->low transitions.
- sustained >1 kW plateau: AMBIGUOUS by shape. A De'Longhi Dedica double runs the
  thermoblock flat-out (~22 s solid), which is identical to a heat-up plateau.
  Resolved with CONTEXT: a plateau on a warm machine (recently used) is a brew;
  on a cold machine (long idle before it) it's the warm-up.

Caveat: warm STEAM is also a plateau and is power-indistinguishable from a warm
brew, so it can be counted as a brew. Long plateaus (> max brew duration) are
treated as steam/hot-water; otherwise tune via docs/power-traces recordings.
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

    # Warm = the machine was used recently (short idle before this cycle). Unknown
    # idle (first cycle) is treated as cold, the safe default for a warm-up.
    warm = idle_before_s is not None and idle_before_s < thresholds.warm_window_seconds

    # Sustained >1 kW plateau: heat-up vs brew can only be told apart by context.
    if max_high_run_s >= thresholds.sustained_heat_run_seconds:
        if not warm:
            # Cold machine -> this plateau is the warm-up.
            return "steam_or_hot_water", "sustained_heating"
        # Warm machine -> the thermoblock saturating during an extraction (a Dedica
        # double runs the element flat-out). Treat as a brew within plausible bounds.
        if duration_s < thresholds.min_duration_seconds:
            return "ignored", "too_short"
        if duration_s > thresholds.max_duration_seconds:
            # Too long for a shot -> steam / hot water.
            return "steam_or_hot_water", "plateau_too_long"
        if energy_wh is not None and energy_wh > thresholds.max_energy_wh:
            return "steam_or_hot_water", "energy_too_high"
        return "brew", "warm_plateau"

    # Choppy candidate: the pump repeatedly chops the heater (short / warm shot).
    if duration_s < thresholds.min_duration_seconds:
        return "ignored", "too_short"
    if duration_s > thresholds.max_duration_seconds:
        return "ignored", "too_long"
    if (
        transitions >= thresholds.brew_min_transitions
        and max_power_w >= thresholds.brew_min_peak_w
    ):
        if energy_wh is not None and energy_wh > thresholds.max_energy_wh:
            return "steam_or_hot_water", "energy_too_high"
        return "brew", "matched_profile"

    return "steam_or_hot_water", "no_brew_signature"
