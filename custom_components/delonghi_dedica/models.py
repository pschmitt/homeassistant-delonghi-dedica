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
    # legacy signature-band features (kept for diagnostics; no longer drive verdict)
    signature_seen: bool
    signature_seconds: float
    signature_started_after_s: float | None
    reason: str
    # "single" / "double" for brews, None otherwise (by energy; see _shot_size)
    shot_size: str | None = None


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
    double_shot_min_run_seconds: float
