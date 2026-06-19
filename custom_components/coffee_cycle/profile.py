"""Pure Coffee Cycle profile classification."""

from __future__ import annotations

from .models import Thresholds


def classify_cycle(
    thresholds: Thresholds,
    *,
    duration_s: float,
    energy_wh: float | None,
    signature_seen: bool,
    signature_seconds: float,
    signature_started_after_s: float | None,
) -> tuple[str, str]:
    """Classify a completed coffee-machine candidate."""
    if duration_s < thresholds.min_duration_seconds:
        return "ignored", "too_short"
    if duration_s > thresholds.max_duration_seconds:
        return "ignored", "too_long"
    if not signature_seen:
        return "steam_or_hot_water", "missing_brew_signature"
    if (
        signature_started_after_s is not None
        and signature_started_after_s > thresholds.max_signature_start_seconds
    ):
        return "steam_or_hot_water", "signature_too_late"
    if signature_seconds < thresholds.min_signature_seconds:
        return "steam_or_hot_water", "signature_too_short"
    if energy_wh is not None:
        if energy_wh < thresholds.min_energy_wh:
            return "ignored", "energy_too_low"
        if energy_wh > thresholds.max_energy_wh:
            return "steam_or_hot_water", "energy_too_high"
    return "brew", "matched_profile"
