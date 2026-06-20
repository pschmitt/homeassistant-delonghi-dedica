"""Pure De'Longhi Dedica profile classification.

Pump-floor signal (2026-06, coherent 2PM Gen4 feed) + power-shape/warm-cold
fallback. See docs/power-traces/ (2PM Gen4 traces 2026-06-20).

Primary signal: the vibratory pump runs only while water is pushed through (a
brew or hot water). On a coherent meter it shows as a low ~40 W floor (pf ~0.67)
in the heater-OFF gaps. Steam and heat-ups are heater-only, so their gaps fall
to true zero — no floor. So a heater-engaged, bounded cycle in which the pump
ran (``pump_run_s >= brew_min_pump_seconds``) is a brew; one with no pump is
steam / a heat-up. This directly separates a brew from steam, which power shape
alone cannot. A saturated double can round below the pump-seconds threshold at
1 Hz, so a ``pump_chops`` rescue also flags a brew: a heater-off gap that held
pump floor and was flanked by heater on both sides (a genuine pump stroke that
steam/heat-ups never show — their gaps fall to true zero).

A no-pump cycle is then split by context: the pump floor can't tell steam from a
heat-up (neither runs the pump), but a COLD machine (long idle) holding a
sustained >1 kW plateau is warming up -> ``heating_up``; a WARM no-pump cycle is
``steam_or_hot_water``.

Classifications: ``brew`` / ``steam_or_hot_water`` / ``heating_up`` / ``ignored``.

Fallback (``pump_run_s is None`` — e.g. a meter that can't resolve the floor):
warm/cold + shape heuristics. Once WARM, any heater-engaged cycle within
shot-duration bounds is treated as a brew; on a COLD machine a sustained >1 kW
plateau is the warm-up and a choppy heater-engaged cycle is a brew. Caveat:
in this fallback warm STEAM is power-indistinguishable from a warm brew.

- flush: the heating element never fires (low peak ~35-50 W) but the pump runs
  (water pushed through, no coffee). Heater-off + no pump -> ignored.

Classifications: ``brew`` / ``steam_or_hot_water`` / ``heating_up`` / ``flush`` /
``ignored``.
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
    pump_run_s: float | None = None,
    pump_chops: int | None = None,
) -> tuple[str, str]:
    """Classify a completed candidate from the pump floor + power shape."""
    # Heater never engaged (flat low power, no >~400 W heater burst). If the pump
    # ran, water was pushed through with no heat -> a flush. If nothing pumped, it
    # was a stray low-power blip (e.g. a keep-warm pulse) -> ignore. On a feed with
    # no pump signal we can't tell, so keep the legacy steam/hot-water label.
    if max_power_w < thresholds.flush_max_power_w:
        if pump_run_s is None:
            return "steam_or_hot_water", "no_heater"
        if pump_run_s > 0:
            return "flush", "pump_only"
        return "ignored", "no_heater_no_pump"

    over_energy = energy_wh is not None and energy_wh > thresholds.max_energy_wh

    # Primary path: the pump floor (heater-off-gap low-power band) directly tells a
    # dispense (brew / hot water) from heater-only steam or a heat-up.
    if pump_run_s is not None:
        if duration_s < thresholds.min_duration_seconds:
            return "ignored", "too_short"
        # Pump seconds is the main tell, but a heavily saturated double can round
        # *below* the 1-sample threshold at 1 Hz. A "chop" (a heater-off gap that
        # held pump floor and was flanked by heater on both sides) is a genuine
        # mid-cycle pump stroke that steam/heat-ups never produce — rescue on it.
        pumped = pump_run_s >= thresholds.brew_min_pump_seconds
        chopped = pump_chops is not None and pump_chops >= thresholds.brew_min_pump_chops
        if not (pumped or chopped):
            # Heater engaged but no pump ran. On a COLD machine that's a warm-up:
            # you can't brew without the pump and you can't steam before heating, so
            # a cold heater-only cycle is always heating up — whether it's a smooth
            # plateau or the choppy bang-bang of a cold thermoblock. WARM + no pump
            # is steam / hot water.
            cold = (
                idle_before_s is None
                or idle_before_s >= thresholds.warm_window_seconds
            )
            if cold:
                reason = (
                    "sustained_heating"
                    if max_high_run_s >= thresholds.sustained_heat_run_seconds
                    else "cold_no_pump"
                )
                return "heating_up", reason
            return "steam_or_hot_water", "no_pump"
        # The pump ran: water was dispensed.
        if duration_s > thresholds.max_duration_seconds:
            return "steam_or_hot_water", "long_dispense"
        if over_energy:
            return "steam_or_hot_water", "energy_too_high"
        return "brew", "pump_detected" if pumped else "pump_chopped"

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
        return "heating_up", "sustained_heating"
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
