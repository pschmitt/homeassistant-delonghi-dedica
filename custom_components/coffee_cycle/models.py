"""Models for Coffee Cycle."""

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
    signature_seen: bool
    signature_seconds: float
    signature_started_after_s: float | None
    reason: str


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
