"""Models for De'Longhi Dedica."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class CycleResult:
    """Completed coffee-machine cycle result."""

    classification: str
    started_at: datetime
    ended_at: datetime
    duration_s: float
    energy_wh: float | None
    max_power_w: float
    # power-shape features (2026-06 redesign)
    transitions: int
    max_high_run_s: float
    low_power_seconds: float
    # pump-floor feature: seconds the (inductive) pump ran in heater-off gaps
    # (2026-06 — the signal that separates a brew from steam/heat-up)
    pump_run_s: float
    # pump "chops": heater-off gaps that contained pump floor AND were flanked by
    # heater on both sides (high -> pump-band -> high). A genuine mid-cycle pump
    # stroke, as opposed to an end-of-cycle ramp transient (high -> pump -> zero).
    # Catches a saturated double whose pump_run_s rounds below brew_min_pump_seconds.
    pump_chops: int
    # legacy signature-band features (kept for diagnostics; no longer drive verdict)
    signature_seen: bool
    signature_seconds: float
    signature_started_after_s: float | None
    reason: str


@dataclass(slots=True)
class GrindResult:
    """A completed coffee-grinder run."""

    started_at: datetime
    ended_at: datetime
    duration_s: float
    energy_wh: float | None


@dataclass(slots=True)
class Thresholds:
    """Runtime detection thresholds."""

    start_threshold_w: float
    idle_threshold_w: float
    start_confirm_seconds: float
    idle_confirm_seconds: float
    cooldown_seconds: float
    min_duration_seconds: float
    max_duration_seconds: float
    min_energy_wh: float
    max_energy_wh: float
    signature_min_w: float
    signature_max_w: float
    signature_confirm_seconds: float
    min_signature_seconds: float
    max_signature_start_seconds: float
    # power-shape features (2026-06 redesign)
    flush_max_power_w: float
    high_power_w: float
    transition_high_w: float
    low_power_w: float
    sustained_heat_run_seconds: float
    brew_min_transitions: int
    brew_min_peak_w: float
    warm_window_seconds: float
    # pump detection (2026-06 — coherent 2PM feed)
    pump_floor_min_w: float
    pump_floor_max_w: float
    brew_min_pump_seconds: float
    brew_min_pump_chops: int = 1
    # Inductive-pump signature gate: a pump-band sample only counts as real pump
    # floor if its current and power-factor match the vibratory pump (low current,
    # moderate pf ~0.6). Rejects heater on/off ramp transients that also land in
    # the power band but are incoherent (high current or pf far from ~0.6).
    pump_i_min: float = 0.20
    pump_i_max: float = 0.45
    pump_pf_min: float = 0.50
    pump_pf_max: float = 0.72
    # Flush start: a pump-only flush never crosses the heater start threshold, and
    # its vibratory pump pulses to ~0 W between strokes, so it can't be confirmed by
    # continuous power. Start a (flush) cycle once this many gated pump-band strokes
    # are seen, each within pump_window_seconds of the last.
    flush_start_strokes: int = 3
    pump_window_seconds: float = 4.0
    # Seed the cycle's features (pump run/chops, transitions, plateau) from this
    # many seconds of pre-roll before the cycle starts. A brew's pre-infusion pump
    # often happens before the start is confirmed (and is consumed as the start
    # trigger), so without this its strongest pump signal would be lost.
    preroll_feature_seconds: float = 20.0
    # "Ready" (heated up): the machine is at brewing temperature after any
    # heater-engaged cycle; it stays ready until this long with no further heater
    # activity (cooled down / the machine's own auto power-off).
    ready_timeout_seconds: float = 1800.0
