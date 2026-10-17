"""Diagnostics for De'Longhi Dedica."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .tracker import CoffeeCycleTracker


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    tracker: CoffeeCycleTracker | None = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    result = tracker.last_result if tracker and tracker.last_result else None
    return {
        "entry": {
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "tracker": None
        if tracker is None
        else {
            "active": tracker.active,
            "current_power_w": tracker.current_power_w,
            "started_at": tracker.started_at.isoformat() if tracker.started_at else None,
            "current_duration_s": tracker.current_duration_s,
            "current_energy_wh": tracker.current_energy_wh,
            "signature_seen": tracker.signature_seen,
            "signature_seconds": tracker.signature_seconds,
            "signature_started_after_s": tracker.signature_started_after_s,
            "max_power_w": tracker.max_power_w,
            "in_cooldown": tracker.in_cooldown,
            "cooldown_until": tracker.cooldown_until.isoformat()
            if tracker.cooldown_until
            else None,
            "today_count": tracker.today_count,
            "total_brews": tracker.total_brews,
            "last_result": None
            if result is None
            else {
                "classification": result.classification,
                "reason": result.reason,
                "duration_s": result.duration_s,
                "energy_wh": result.energy_wh,
                "max_power_w": result.max_power_w,
                "signature_seen": result.signature_seen,
                "signature_seconds": result.signature_seconds,
                "signature_started_after_s": result.signature_started_after_s,
            },
        },
    }
