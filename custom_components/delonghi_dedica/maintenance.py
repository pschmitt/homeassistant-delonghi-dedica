"""Learn a machine's warning interval from explicitly confirmed observations."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from statistics import median


@dataclass
class DescalingHistory:
    """Persistent maintenance history; power alone cannot observe the orange LED."""

    last_descaled_at: str | None = None
    warning_seen_at: str | None = None
    brews: int = 0
    water_ml: float = 0.0
    pump_seconds: float = 0.0
    pump_tracking_started_at: str | None = None
    water_source: str = "unknown"
    hardness_setting: str = "unknown"
    observations: list[dict] = field(default_factory=list)

    @classmethod
    def restore(cls, data: dict) -> DescalingHistory:
        """Accept only known fields from our own persisted state."""
        return cls(**{key: value for key, value in data.items() if key in cls.__dataclass_fields__})

    def snapshot(self) -> dict:
        return asdict(self)

    def mark_descaled(self, now: datetime) -> None:
        """Start a new interval only after the user confirms completion."""
        self.last_descaled_at = now.isoformat()
        self.warning_seen_at = None
        self.brews = 0
        self.water_ml = 0.0
        self.pump_seconds = 0.0
        self.pump_tracking_started_at = now.isoformat()

    def mark_warning(self, now: datetime) -> None:
        """Capture the usage when the LED appears; duplicate presses are harmless."""
        if self.last_descaled_at is None or self.warning_seen_at is not None:
            return
        self.warning_seen_at = now.isoformat()
        days = (now - datetime.fromisoformat(self.last_descaled_at)).total_seconds() / 86400
        if days <= 0 or self.water_ml <= 0 or self.brews <= 0:
            return
        self.observations.append(
            {
                "observed_at": now.isoformat(),
                "days": days,
                "brews": self.brews,
                "water_ml": self.water_ml,
                "pump_seconds": self.pump_seconds,
                "pump_tracking_started_at": self.pump_tracking_started_at,
                "water_source": self.water_source,
                "hardness_setting": self.hardness_setting,
            }
        )
        self.observations = self.observations[-12:]

    @property
    def matching_observations(self) -> list[dict]:
        return [
            o
            for o in self.observations
            if o.get("water_source") == self.water_source
            and o.get("hardness_setting") == self.hardness_setting
        ]

    @property
    def brews_remaining(self) -> int | None:
        observations = self.matching_observations
        if not observations or self.last_descaled_at is None:
            return None
        if self.warning_seen_at is not None:
            return 0
        return max(0, round(median(o["brews"] for o in observations) - self.brews))

    def expected_warning_at(self, now: datetime) -> datetime | None:
        """Project the learned water budget using this interval's daily water use.

        Wait seven days before estimating a rate. This predicts the LED, not a
        measured amount of limescale. Do not invent a factory threshold.
        """
        observations = self.matching_observations
        if not observations or self.last_descaled_at is None:
            return None
        if self.warning_seen_at is not None:
            return datetime.fromisoformat(self.warning_seen_at)
        start = datetime.fromisoformat(self.last_descaled_at)
        days = (now - start).total_seconds() / 86400
        if days < 7 or self.water_ml <= 0:
            return None
        budget = median(o["water_ml"] for o in observations)
        remaining_days = max(0.0, budget - self.water_ml) / (self.water_ml / days)
        return now + timedelta(days=remaining_days)
