"""Pure De'Longhi Dedica profile classification.

Power-shape model (2026-06 redesign — see coffee_cycle_traces/README.md for the
labeled traces this is based on). The old 30-300 W "extraction signature band"
was unreliable: on this machine pump and heater run together so brew power lands
389-1410 W (never in-band), while a heat-up's heater switch-off transients alias
*into* the band (fake signature). It classified backwards.

What actually separates the cycles (1 Hz power):

- flush / hot water: the heating element never fires -> low peak power (~35 W flat).
- heat-up / steam: a sustained heating plateau, not chopped by the pump -> a long
  run above HIGH_POWER and very few high<->low transitions.
- brew: the pump repeatedly chops the heater -> many high<->low transitions and a
  high peak, power crashing toward zero between strokes.

Average power, idle fraction and volatility (CV) all FAIL, because a brew on an
already-hot machine fires the heater hard and looks heater-dominated.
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
) -> tuple[str, str]:
    """Classify a completed coffee-machine candidate from its power shape.

    Definitive non-brew shapes (flush, sustained heating) are checked first, so a
    short steam/flush is labelled correctly instead of being lumped into
    "ignored/too_short" by the duration gate.
    """
    # Flush / hot water: the heating element never really engages (flat low power).
    if max_power_w < thresholds.flush_max_power_w:
        return "steam_or_hot_water", "no_heater"

    # Heat-up / steam: a sustained heating plateau. A brew's pump chops the heater
    # every ~1-2 s, so it physically cannot hold >1 kW this long (observed brews
    # max ~3 s; heat-ups / steam 6-15 s). This alone is decisive — independent of
    # transitions, since a PID maintenance tail can add a few crossings to a heat-up.
    if max_high_run_s >= thresholds.sustained_heat_run_seconds:
        return "steam_or_hot_water", "sustained_heating"

    # Duration gates only apply to brew-shaped candidates.
    if duration_s < thresholds.min_duration_seconds:
        return "ignored", "too_short"
    if duration_s > thresholds.max_duration_seconds:
        return "ignored", "too_long"

    # Brew: pump pulses chop the heater -> many high<->low transitions + a high peak.
    if (
        transitions >= thresholds.brew_min_transitions
        and max_power_w >= thresholds.brew_min_peak_w
    ):
        if energy_wh is not None and energy_wh > thresholds.max_energy_wh:
            return "steam_or_hot_water", "energy_too_high"
        return "brew", "matched_profile"

    return "steam_or_hot_water", "no_brew_signature"
