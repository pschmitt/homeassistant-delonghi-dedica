"""Coffee-grinder run detector.

Far simpler than the espresso-machine cycle detector: a grind is a clean block
of power (~130 W on the Dedica grinder) bracketed by zero. So watch the grinder's
power sensor, treat a confirmed rise above ``grind_start_w`` as the start of a
grind and a confirmed drop below ``grind_idle_w`` as the end. Grind *duration* is
recorded for info only — it is user-configurable on the grinder, so it is never
used as a detection gate (a 0.5 s floor only filters electrical noise).

Lives in the same config entry as the espresso machine but is exposed as its own
device ("Coffee Grinder"). Reads the grinder power (and optional energy) sensor
on switch:1 of the shared Shelly.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.util import dt as dt_util

from .const import (
    CONF_GRINDER_ENERGY_SENSOR,
    CONF_GRINDER_POWER_SENSOR,
    DEFAULT_GRINDER_ENERGY_SENSOR,
    DEFAULT_GRINDER_POWER_SENSOR,
)
from .models import GrindResult
from .parameters import PARAMS

_LOGGER = logging.getLogger(__name__)


class GrinderTracker:
    """Detects grinder runs from its power sensor."""

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry) -> None:
        self.hass = hass
        self.config_entry = config_entry

        self.grinding = False
        self.started_at: datetime | None = None
        self.last_result: GrindResult | None = None
        self.grinds_today = 0
        self.total_grinds = 0
        self.today = dt_util.now().date()

        # Bean accounting: estimates from grind time, the hopper level is only
        # known after a confirmed refill (like the water tank).
        self.beans_used_g = 0.0
        self.beans_since_refill_g = 0.0
        self.last_beans_g: float | None = None
        self.last_bean_refill_at: datetime | None = None
        # Runtime-adjustable via number entities (restored there); PARAMS are defaults.
        self.grind_beans_g_per_second = float(PARAMS["grind_beans_g_per_second"])
        self.bean_hopper_capacity_g = float(PARAMS["bean_hopper_capacity_g"])
        self.low_beans_threshold_g = float(PARAMS["low_beans_threshold_g"])

        self.current_power_w: float | None = None
        self._start_energy_kwh: float | None = None

        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[Callable[[], None]] = []
        self._start_cancel: Callable[[], None] | None = None
        self._stop_cancel: Callable[[], None] | None = None

    # --- config / thresholds (from parameters.yaml, grinder is simple) ---

    @property
    def power_sensor(self) -> str:
        return self.config_entry.options.get(
            CONF_GRINDER_POWER_SENSOR,
            self.config_entry.data.get(CONF_GRINDER_POWER_SENSOR, DEFAULT_GRINDER_POWER_SENSOR),
        )

    @property
    def energy_sensor(self) -> str | None:
        return self.config_entry.options.get(
            CONF_GRINDER_ENERGY_SENSOR,
            self.config_entry.data.get(CONF_GRINDER_ENERGY_SENSOR, DEFAULT_GRINDER_ENERGY_SENSOR),
        )

    @property
    def _start_w(self) -> float:
        return float(PARAMS["grind_start_w"])

    @property
    def _idle_w(self) -> float:
        return float(PARAMS["grind_idle_w"])

    @property
    def _start_confirm_s(self) -> float:
        return float(PARAMS["grind_start_confirm_seconds"])

    @property
    def _idle_confirm_s(self) -> float:
        return float(PARAMS["grind_idle_confirm_seconds"])

    @property
    def _min_duration_s(self) -> float:
        return float(PARAMS["grind_min_duration_seconds"])

    # --- bean accounting ---

    @property
    def beans_remaining_g(self) -> float | None:
        if self.last_bean_refill_at is None:
            return None
        return max(0.0, self.bean_hopper_capacity_g - self.beans_since_refill_g)

    @property
    def beans_low(self) -> bool | None:
        remaining = self.beans_remaining_g
        if remaining is None:
            return None
        return remaining <= self.low_beans_threshold_g

    @property
    def grinds_remaining(self) -> int | None:
        """Grinds left at the last grind's dose."""
        remaining = self.beans_remaining_g
        if remaining is None or not self.last_beans_g:
            return None
        return int(remaining // self.last_beans_g)

    @callback
    def mark_beans_refilled(self) -> None:
        """User confirms a full hopper; never inferred from power."""
        self.last_bean_refill_at = dt_util.utcnow()
        self.beans_since_refill_g = 0.0
        self._async_notify()

    @callback
    def set_bean_counters(
        self,
        *,
        beans_used_g: float | None = None,
        beans_remaining_g: float | None = None,
    ) -> None:
        """Overwrite bean accounting, e.g. after a partial refill or weighing."""
        if beans_used_g is not None:
            self.beans_used_g = beans_used_g
        if beans_remaining_g is not None:
            if self.last_bean_refill_at is None:
                self.last_bean_refill_at = dt_util.utcnow()
            self.beans_since_refill_g = max(0.0, self.bean_hopper_capacity_g - beans_remaining_g)
        self._async_notify()

    # --- listeners ---

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)

        @callback
        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    @callback
    def _async_notify(self) -> None:
        self._roll_today()
        for listener in self._listeners:
            listener()

    # --- lifecycle ---

    async def async_start(self) -> None:
        entities = [self.power_sensor]
        if self.energy_sensor:
            entities.append(self.energy_sensor)
        current = self.hass.states.get(self.power_sensor)
        if current is not None:
            self.current_power_w = _as_float(current)
        self._unsubs.append(
            async_track_state_change_event(self.hass, entities, self._async_state_changed)
        )
        self._evaluate(self.current_power_w)

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._cancel_start()
        self._cancel_stop()

    @callback
    def _async_state_changed(self, event: Event) -> None:
        new_state: State | None = event.data.get("new_state")
        if new_state is None:
            return
        if new_state.entity_id == self.power_sensor:
            self.current_power_w = _as_float(new_state)
            self._evaluate(self.current_power_w)
        self._async_notify()

    @callback
    def _evaluate(self, power: float | None) -> None:
        if power is None:
            return
        if not self.grinding:
            if power >= self._start_w:
                self._schedule_start()
            else:
                self._cancel_start()
        elif power < self._idle_w:
            self._schedule_stop()
        else:
            self._cancel_stop()

    @callback
    def _schedule_start(self) -> None:
        if self._start_cancel is not None:
            return
        self._start_cancel = async_call_later(
            self.hass, self._start_confirm_s, self._async_confirm_start
        )

    @callback
    def _async_confirm_start(self, _now) -> None:
        self._start_cancel = None
        if self.grinding or self.current_power_w is None or self.current_power_w < self._start_w:
            return
        self._start_grind()

    @callback
    def _start_grind(self) -> None:
        self.grinding = True
        self.started_at = dt_util.utcnow()
        self._start_energy_kwh = self._energy_kwh()
        _LOGGER.info("Grinder run started at %.0f W", self.current_power_w or 0.0)
        self._async_notify()

    @callback
    def _schedule_stop(self) -> None:
        if self._stop_cancel is not None:
            return
        self._stop_cancel = async_call_later(
            self.hass, self._idle_confirm_s, self._async_confirm_stop
        )

    @callback
    def _async_confirm_stop(self, _now) -> None:
        self._stop_cancel = None
        if not self.grinding or (self.current_power_w or 0.0) >= self._idle_w:
            return
        self._stop_grind()

    @callback
    def _stop_grind(self) -> None:
        if self.started_at is None:
            self.grinding = False
            return
        ended_at = dt_util.utcnow() - timedelta(seconds=self._idle_confirm_s)
        duration_s = max(0.0, (ended_at - self.started_at).total_seconds())
        self.grinding = False
        if duration_s < self._min_duration_s:
            # Electrical blip, not a real grind.
            self.started_at = None
            self._async_notify()
            return
        self.last_result = GrindResult(
            started_at=self.started_at,
            ended_at=ended_at,
            duration_s=duration_s,
            energy_wh=self._energy_delta_wh(),
        )
        self.last_beans_g = duration_s * self.grind_beans_g_per_second
        self.beans_used_g += self.last_beans_g
        self.beans_since_refill_g += self.last_beans_g
        self._roll_today()
        self.grinds_today += 1
        self.total_grinds += 1
        self.started_at = None
        _LOGGER.info("Grinder run finished (%.1fs)", duration_s)
        self._async_notify()

    @callback
    def reset_counters(self, *, reset_today: bool = True, reset_total: bool = False) -> None:
        self._roll_today()
        if reset_today:
            self.grinds_today = 0
        if reset_total:
            self.total_grinds = 0
        self._async_notify()

    @callback
    def _roll_today(self) -> None:
        today = dt_util.now().date()
        if today != self.today:
            self.today = today
            self.grinds_today = 0

    def _energy_kwh(self) -> float | None:
        if not self.energy_sensor:
            return None
        return _as_float(self.hass.states.get(self.energy_sensor))

    def _energy_delta_wh(self) -> float | None:
        start = self._start_energy_kwh
        current = self._energy_kwh()
        if start is None or current is None:
            return None
        return max(0.0, (current - start) * 1000)

    @callback
    def _cancel_start(self) -> None:
        if self._start_cancel is not None:
            self._start_cancel()
            self._start_cancel = None

    @callback
    def _cancel_stop(self) -> None:
        if self._stop_cancel is not None:
            self._stop_cancel()
            self._stop_cancel = None

    def restore_state(
        self,
        *,
        grinds_today: int,
        total_grinds: int,
        today: str | None,
        last_result: GrindResult | None,
    ) -> None:
        self.grinds_today = grinds_today
        self.total_grinds = total_grinds
        if today:
            self.today = datetime.fromisoformat(today).date()
        self.last_result = last_result


def _as_float(state: State | None) -> float | None:
    if state is None or state.state in ("unknown", "unavailable"):
        return None
    try:
        return float(state.state)
    except (TypeError, ValueError):
        return None
