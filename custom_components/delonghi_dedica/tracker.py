"""Coffee-machine cycle detector."""

from __future__ import annotations

import json
import logging
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BREW_MIN_PEAK_W,
    CONF_BREW_MIN_PUMP_CHOPS,
    CONF_BREW_MIN_PUMP_SECONDS,
    CONF_BREW_MIN_TRANSITIONS,
    CONF_COOLDOWN_SECONDS,
    CONF_ENERGY_SENSOR,
    CONF_FLUSH_MAX_POWER_W,
    CONF_FLUSH_START_STROKES,
    CONF_HIGH_POWER_W,
    CONF_IDLE_CONFIRM_SECONDS,
    CONF_IDLE_THRESHOLD_W,
    CONF_LOW_POWER_W,
    CONF_MAX_DURATION_SECONDS,
    CONF_MAX_ENERGY_WH,
    CONF_MAX_SIGNATURE_START_SECONDS,
    CONF_MIN_DURATION_SECONDS,
    CONF_MIN_ENERGY_WH,
    CONF_MIN_SIGNATURE_SECONDS,
    CONF_POWER_SENSOR,
    CONF_PREROLL_FEATURE_SECONDS,
    CONF_PUMP_FLOOR_MAX_W,
    CONF_PUMP_FLOOR_MIN_W,
    CONF_PUMP_I_MAX,
    CONF_PUMP_I_MIN,
    CONF_PUMP_PF_MAX,
    CONF_PUMP_PF_MIN,
    CONF_PUMP_WINDOW_SECONDS,
    CONF_READY_TIMEOUT_SECONDS,
    CONF_SIGNATURE_CONFIRM_SECONDS,
    CONF_SIGNATURE_MAX_W,
    CONF_SIGNATURE_MIN_W,
    CONF_START_CONFIRM_SECONDS,
    CONF_START_THRESHOLD_W,
    CONF_SUSTAINED_HEAT_RUN_SECONDS,
    CONF_TRANSITION_HIGH_W,
    CONF_WARM_WINDOW_SECONDS,
    DEFAULT_BREW_MIN_PEAK_W,
    DEFAULT_BREW_MIN_PUMP_CHOPS,
    DEFAULT_BREW_MIN_PUMP_SECONDS,
    DEFAULT_BREW_MIN_TRANSITIONS,
    DEFAULT_COOLDOWN_SECONDS,
    DEFAULT_FLUSH_MAX_POWER_W,
    DEFAULT_FLUSH_START_STROKES,
    DEFAULT_HIGH_POWER_W,
    DEFAULT_IDLE_CONFIRM_SECONDS,
    DEFAULT_IDLE_THRESHOLD_W,
    DEFAULT_LOW_POWER_W,
    DEFAULT_MAX_DURATION_SECONDS,
    DEFAULT_MAX_ENERGY_WH,
    DEFAULT_MAX_SIGNATURE_START_SECONDS,
    DEFAULT_MIN_DURATION_SECONDS,
    DEFAULT_MIN_ENERGY_WH,
    DEFAULT_MIN_SIGNATURE_SECONDS,
    DEFAULT_PREROLL_FEATURE_SECONDS,
    DEFAULT_PUMP_FLOOR_MAX_W,
    DEFAULT_PUMP_FLOOR_MIN_W,
    DEFAULT_PUMP_I_MAX,
    DEFAULT_PUMP_I_MIN,
    DEFAULT_PUMP_PF_MAX,
    DEFAULT_PUMP_PF_MIN,
    DEFAULT_PUMP_WINDOW_SECONDS,
    DEFAULT_READY_TIMEOUT_SECONDS,
    DEFAULT_SIGNATURE_CONFIRM_SECONDS,
    DEFAULT_SIGNATURE_MAX_W,
    DEFAULT_SIGNATURE_MIN_W,
    DEFAULT_START_CONFIRM_SECONDS,
    DEFAULT_START_THRESHOLD_W,
    DEFAULT_SUSTAINED_HEAT_RUN_SECONDS,
    DEFAULT_TRANSITION_HIGH_W,
    DEFAULT_WARM_WINDOW_SECONDS,
)
from .maintenance import DescalingHistory
from .models import CycleResult, Thresholds
from .parameters import PARAMS
from .profile import classify_cycle

_LOGGER = logging.getLogger(__name__)

# Cap on debug trace files kept on disk (oldest pruned) so recording can be left
# on without filling the disk over time.
MAX_TRACE_FILES = 20


class CoffeeCycleTracker:
    """Event-driven coffee cycle detector.

    The detector treats high power as a candidate session, but only counts a
    session as a brew if it later shows the configured low-power modulation
    signature and ends within plausible duration/energy limits.
    """

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry) -> None:
        self.hass = hass
        self.config_entry = config_entry

        self.active = False
        self.started_at: datetime | None = None
        self.ended_at: datetime | None = None
        self.last_result: CycleResult | None = None
        self.last_brew_at: datetime | None = None
        self.maintenance = DescalingHistory()
        self.water_used_ml = 0.0
        self.water_since_refill_ml = 0.0
        self.last_water_ml: float | None = None
        self.last_refill_at: datetime | None = None
        # Runtime-adjustable via number entities (restored there); PARAMS are defaults.
        self.brew_water_ml_per_second = float(PARAMS["brew_water_ml_per_second"])
        self.low_water_threshold_ml = float(PARAMS["low_water_threshold_ml"])
        self.descaling_recording = False
        self.descaling_suspected = False
        self.last_descaling_suspected_at: datetime | None = None
        self._maintenance_samples = deque(maxlen=7200)
        self._pump_intervals = deque(maxlen=3600)
        self._descaling_cancel: Callable[[], None] | None = None
        self.today_count = 0
        self.total_brews = 0
        self.today = dt_util.now().date()

        # "Ready" (heated up): True once a heater-engaged cycle brought the machine
        # to temperature; cleared by a timer ready_timeout_seconds after the last
        # heater activity (cooled down / machine auto power-off).
        self.ready = False
        self.last_heater_at: datetime | None = None
        self._ready_cancel: Callable[[], None] | None = None

        self.start_energy_kwh: float | None = None
        self.max_power_w = 0.0
        # power-shape features (2026-06 redesign)
        self.transitions = 0
        self.max_high_run_s = 0.0
        self.low_power_seconds = 0.0
        # pump-floor feature: seconds power sat in the pump band (heater-off-gap
        # floor) -> the inductive pump was running -> water was dispensed.
        self.pump_run_s = 0.0
        # pump "chops": heater-off gaps that held pump floor AND were flanked by
        # heater on both sides (high -> pump band -> high) -> genuine pump strokes.
        self.pump_chops = 0
        self._gap_after_high = False  # we've dropped below heater-high since a high
        self._gap_had_pump = False  # the current sub-high gap held a pump-band sample
        # Early verdict: the pump only runs to dispense, so the instant the pump
        # rule is met mid-cycle we already know it's a brew — no need to wait for
        # the cycle to end. (Steam/heat-up can only be decided by absence of pump,
        # i.e. at the end, so there is no symmetric early signal for them.)
        self.brew_confirmed = False
        self._cur_high_run_s = 0.0
        self._was_high = False
        self.signature_seen = False
        self.signature_seconds = 0.0
        self.signature_started_after_s: float | None = None
        self.current_power_w: float | None = None
        # Current and (derived) power factor of the latest sample, for the pump
        # signature gate. Kept in lockstep with current_power_w.
        self.current_i: float | None = None
        self.current_pf: float | None = None
        # Flush start: count gated pump-band strokes in a rolling window while idle
        # (a flush's pump pulses, so it can't be confirmed by continuous power).
        self._pump_strokes = 0
        self._last_pump_at: datetime | None = None

        # warm/cold context: idle time before the current cycle started
        self.idle_before_s: float | None = None
        self._last_activity_end: datetime | None = None

        # debug trace recording (toggled by the switch entity)
        self.debug_recording = False
        self._preroll: deque[tuple[datetime, float]] = deque(maxlen=120)
        self._samples: list[tuple[datetime, float]] = []

        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[Callable[[], None]] = []
        self._start_cancel: Callable[[], None] | None = None
        self._idle_cancel: Callable[[], None] | None = None
        self._signature_cancel: Callable[[], None] | None = None
        self._cooldown_until: datetime | None = None
        self._last_power_changed_at: datetime | None = None
        self._signature_band_started_at: datetime | None = None

    @property
    def tank_remaining_ml(self) -> float | None:
        if self.last_refill_at is None:
            return None
        return max(0.0, PARAMS["tank_capacity_ml"] - self.water_since_refill_ml)

    @property
    def water_low(self) -> bool | None:
        remaining = self.tank_remaining_ml
        if remaining is None:
            return None
        return remaining <= self.low_water_threshold_ml

    @callback
    def mark_tank_refilled(self) -> None:
        """User confirms a full tank; never infer refills from power."""
        self.last_refill_at = dt_util.utcnow()
        self.water_since_refill_ml = 0.0
        self._async_notify()

    @callback
    def _track_maintenance(self, now: datetime) -> None:
        """Detect a prolonged repeating pump pattern independently of cycle splits.

        Require coherent current/PF readings and reject stale sampling intervals.
        This is deliberately a suspicion: repeated flushing can look identical.
        """
        previous = self._last_power_changed_at
        if previous is None:
            return
        dt = (now - previous).total_seconds()
        cutoff = now - timedelta(seconds=PARAMS["descaling_window_seconds"])
        while self._pump_intervals and self._pump_intervals[0][0] < cutoff:
            self._pump_intervals.popleft()
        if not (
            0 < dt <= 5
            and self.current_i is not None
            and self.current_pf is not None
            and self._in_pump_band(self.current_power_w, self.current_i, self.current_pf)
        ):
            return
        if self.maintenance.last_descaled_at is not None and not self.descaling_recording:
            self.maintenance.pump_seconds += dt
        self._pump_intervals.append((now, dt))
        intervals = list(self._pump_intervals)
        bursts = 1 + sum(
            (b[0] - a[0]).total_seconds() > 5 for a, b in zip(intervals, intervals[1:])
        )
        if (
            bursts >= PARAMS["descaling_min_bursts"]
            and (now - intervals[0][0]).total_seconds() >= PARAMS["descaling_min_span_seconds"]
            and sum(sample[1] for sample in intervals) >= PARAMS["descaling_min_pump_seconds"]
        ):
            if not self.descaling_suspected:
                self.last_descaling_suspected_at = now
                _LOGGER.info("Possible descaling detected; repeated prolonged pumping")
            self.descaling_suspected = True
        if self.descaling_suspected:
            if self._descaling_cancel is not None:
                self._descaling_cancel()
            self._descaling_cancel = async_call_later(
                self.hass, PARAMS["descaling_idle_seconds"], self._end_descaling_suspicion
            )

    @callback
    def _end_descaling_suspicion(self, _now) -> None:
        self._descaling_cancel = None
        self.descaling_suspected = False
        if self.debug_recording and not self.descaling_recording:
            self.save_descaling_trace(manual=False)
        self._pump_intervals.clear()
        self._async_notify()

    @callback
    def save_descaling_trace(self, *, manual: bool) -> None:
        if self._maintenance_samples:
            samples = list(self._maintenance_samples)
            t0 = samples[0][0]
            path = Path(self.hass.config.path("delonghi_dedica_traces", "descaling"))
            label = "manual" if manual else "suspected"
            path /= dt_util.utcnow().strftime(f"%Y%m%dT%H%M%S_{label}.json")
            self.hass.async_add_executor_job(
                _write_json,
                path,
                {
                    "classification": "descaling_manual" if manual else "descaling_suspected",
                    "confirmed": manual,
                    "started_at": t0.isoformat(),
                    "ended_at": samples[-1][0].isoformat(),
                    "samples": [_sample_dict(t0, *sample) for sample in samples],
                },
            )

    @property
    def thresholds(self) -> Thresholds:
        """Return runtime thresholds.

        Source of truth is parameters.yaml (via the DEFAULT_* constants). Per-entry
        config-flow *options* are intentionally ignored here: the flow used to
        freeze a full snapshot of the defaults into the entry at setup, which then
        shadowed parameters.yaml forever (stale min_duration/cooldown/etc.). Tuning
        is done in parameters.yaml + restart, as designed.
        """
        opt: dict = {}
        return Thresholds(
            start_threshold_w=float(opt.get(CONF_START_THRESHOLD_W, DEFAULT_START_THRESHOLD_W)),
            idle_threshold_w=float(opt.get(CONF_IDLE_THRESHOLD_W, DEFAULT_IDLE_THRESHOLD_W)),
            start_confirm_seconds=float(
                opt.get(CONF_START_CONFIRM_SECONDS, DEFAULT_START_CONFIRM_SECONDS)
            ),
            idle_confirm_seconds=float(
                opt.get(CONF_IDLE_CONFIRM_SECONDS, DEFAULT_IDLE_CONFIRM_SECONDS)
            ),
            cooldown_seconds=float(opt.get(CONF_COOLDOWN_SECONDS, DEFAULT_COOLDOWN_SECONDS)),
            min_duration_seconds=float(
                opt.get(CONF_MIN_DURATION_SECONDS, DEFAULT_MIN_DURATION_SECONDS)
            ),
            max_duration_seconds=float(
                opt.get(CONF_MAX_DURATION_SECONDS, DEFAULT_MAX_DURATION_SECONDS)
            ),
            min_energy_wh=float(opt.get(CONF_MIN_ENERGY_WH, DEFAULT_MIN_ENERGY_WH)),
            max_energy_wh=float(opt.get(CONF_MAX_ENERGY_WH, DEFAULT_MAX_ENERGY_WH)),
            signature_min_w=float(opt.get(CONF_SIGNATURE_MIN_W, DEFAULT_SIGNATURE_MIN_W)),
            signature_max_w=float(opt.get(CONF_SIGNATURE_MAX_W, DEFAULT_SIGNATURE_MAX_W)),
            signature_confirm_seconds=float(
                opt.get(CONF_SIGNATURE_CONFIRM_SECONDS, DEFAULT_SIGNATURE_CONFIRM_SECONDS)
            ),
            min_signature_seconds=float(
                opt.get(CONF_MIN_SIGNATURE_SECONDS, DEFAULT_MIN_SIGNATURE_SECONDS)
            ),
            max_signature_start_seconds=float(
                opt.get(CONF_MAX_SIGNATURE_START_SECONDS, DEFAULT_MAX_SIGNATURE_START_SECONDS)
            ),
            flush_max_power_w=float(opt.get(CONF_FLUSH_MAX_POWER_W, DEFAULT_FLUSH_MAX_POWER_W)),
            high_power_w=float(opt.get(CONF_HIGH_POWER_W, DEFAULT_HIGH_POWER_W)),
            transition_high_w=float(opt.get(CONF_TRANSITION_HIGH_W, DEFAULT_TRANSITION_HIGH_W)),
            low_power_w=float(opt.get(CONF_LOW_POWER_W, DEFAULT_LOW_POWER_W)),
            sustained_heat_run_seconds=float(
                opt.get(CONF_SUSTAINED_HEAT_RUN_SECONDS, DEFAULT_SUSTAINED_HEAT_RUN_SECONDS)
            ),
            brew_min_transitions=int(
                opt.get(CONF_BREW_MIN_TRANSITIONS, DEFAULT_BREW_MIN_TRANSITIONS)
            ),
            brew_min_peak_w=float(opt.get(CONF_BREW_MIN_PEAK_W, DEFAULT_BREW_MIN_PEAK_W)),
            warm_window_seconds=float(
                opt.get(CONF_WARM_WINDOW_SECONDS, DEFAULT_WARM_WINDOW_SECONDS)
            ),
            pump_floor_min_w=float(opt.get(CONF_PUMP_FLOOR_MIN_W, DEFAULT_PUMP_FLOOR_MIN_W)),
            pump_floor_max_w=float(opt.get(CONF_PUMP_FLOOR_MAX_W, DEFAULT_PUMP_FLOOR_MAX_W)),
            brew_min_pump_seconds=float(
                opt.get(CONF_BREW_MIN_PUMP_SECONDS, DEFAULT_BREW_MIN_PUMP_SECONDS)
            ),
            brew_min_pump_chops=int(opt.get(CONF_BREW_MIN_PUMP_CHOPS, DEFAULT_BREW_MIN_PUMP_CHOPS)),
            pump_i_min=float(opt.get(CONF_PUMP_I_MIN, DEFAULT_PUMP_I_MIN)),
            pump_i_max=float(opt.get(CONF_PUMP_I_MAX, DEFAULT_PUMP_I_MAX)),
            pump_pf_min=float(opt.get(CONF_PUMP_PF_MIN, DEFAULT_PUMP_PF_MIN)),
            pump_pf_max=float(opt.get(CONF_PUMP_PF_MAX, DEFAULT_PUMP_PF_MAX)),
            flush_start_strokes=int(opt.get(CONF_FLUSH_START_STROKES, DEFAULT_FLUSH_START_STROKES)),
            pump_window_seconds=float(
                opt.get(CONF_PUMP_WINDOW_SECONDS, DEFAULT_PUMP_WINDOW_SECONDS)
            ),
            preroll_feature_seconds=float(
                opt.get(CONF_PREROLL_FEATURE_SECONDS, DEFAULT_PREROLL_FEATURE_SECONDS)
            ),
            ready_timeout_seconds=float(
                opt.get(CONF_READY_TIMEOUT_SECONDS, DEFAULT_READY_TIMEOUT_SECONDS)
            ),
        )

    @property
    def in_cooldown(self) -> bool:
        return self._cooldown_until is not None and dt_util.utcnow() < self._cooldown_until

    @property
    def cooldown_until(self) -> datetime | None:
        return self._cooldown_until

    @property
    def current_duration_s(self) -> float | None:
        if not self.active or self.started_at is None:
            return None
        return (dt_util.utcnow() - self.started_at).total_seconds()

    @property
    def current_energy_wh(self) -> float | None:
        if not self.active:
            return None
        return self._energy_delta_wh()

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

    @callback
    def reset_counters(self, *, reset_today: bool = True, reset_total: bool = False) -> None:
        """Reset brew counters."""
        self._roll_today()
        if reset_today:
            self.today_count = 0
        if reset_total:
            self.total_brews = 0
        self._async_notify()

    @callback
    def set_water_counters(
        self,
        *,
        water_used_ml: float | None = None,
        water_since_refill_ml: float | None = None,
        water_since_descaling_ml: float | None = None,
    ) -> None:
        """Overwrite water accounting, e.g. after measuring actual tank depletion."""
        if water_used_ml is not None:
            self.water_used_ml = water_used_ml
        if water_since_refill_ml is not None:
            self.water_since_refill_ml = water_since_refill_ml
        if water_since_descaling_ml is not None:
            self.maintenance.water_ml = water_since_descaling_ml
        self._async_notify()

    async def async_start(self) -> None:
        """Start watching the configured power sensor."""
        if self.maintenance.last_descaled_at is None:
            seed = await self.hass.async_add_executor_job(
                _load_maintenance_seed,
                Path(self.hass.config.path("delonghi_dedica_maintenance_baselines.json")),
                self.config_entry.entry_id,
            )
            if seed:
                self.maintenance.last_descaled_at = seed["last_descaled_at"]
                self.maintenance.water_source = seed.get("water_source", "unknown")
                self.maintenance.hardness_setting = seed.get("hardness_setting", "unknown")
                self.maintenance.brews = max(0, self.total_brews - seed["total_brews_baseline"])
                self.maintenance.water_ml = max(
                    0.0, self.water_used_ml - seed["water_used_baseline_ml"]
                )
                self.maintenance.pump_tracking_started_at = dt_util.utcnow().isoformat()
                self._async_notify()
        power_sensor = self.config_entry.data[CONF_POWER_SENSOR]
        energy_sensor = self.config_entry.data.get(CONF_ENERGY_SENSOR)
        entities = [power_sensor]
        if energy_sensor:
            entities.append(energy_sensor)

        current = self.hass.states.get(power_sensor)
        if current is not None:
            self.current_power_w = _as_float(current)
            self.current_i = _as_opt_float(current.attributes.get("current"))
            self.current_pf = _derive_pf(
                self.current_power_w,
                self.current_i,
                _as_opt_float(current.attributes.get("voltage")),
            )
            self._last_power_changed_at = _state_time(current)

        self._unsubs.append(
            async_track_state_change_event(self.hass, entities, self._async_state_changed)
        )
        self._evaluate_power(self.current_power_w)

    @callback
    def async_stop(self) -> None:
        """Stop listeners and timers."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._cancel_all_timers()
        self._cancel_ready_timer()
        if self._descaling_cancel is not None:
            self._descaling_cancel()
            self._descaling_cancel = None

    @callback
    def _async_state_changed(self, event: Event) -> None:
        new_state: State | None = event.data.get("new_state")
        if new_state is None:
            return
        if new_state.entity_id == self.config_entry.data[CONF_POWER_SENSOR]:
            now = _state_time(new_state)
            self._track_maintenance(now)
            self._record_power_interval(now)
            # Accumulate the interval just ended at the PREVIOUS sample's values,
            # so read/update current_power_w/_i/_pf together, after this call.
            self._accumulate_features(now)
            current = _as_opt_float(new_state.attributes.get("current"))
            voltage = _as_opt_float(new_state.attributes.get("voltage"))
            self.current_power_w = _as_float(new_state)
            self.current_i = current
            self.current_pf = _derive_pf(self.current_power_w, current, voltage)
            self._last_power_changed_at = now
            self._record_sample(now, self.current_power_w, current, voltage)
            if (
                self.debug_recording or self.descaling_recording
            ) and self.current_power_w is not None:
                self._maintenance_samples.append((now, self.current_power_w, current, voltage))
            self._evaluate_power(self.current_power_w)
            self._maybe_confirm_brew()
        self._async_notify()

    @callback
    def _maybe_confirm_brew(self) -> None:
        """Flag a brew as soon as the pump rule is met, mid-cycle.

        The vibratory pump only runs to dispense water, so meeting the pump
        threshold (seconds or chops) is sufficient on its own — we don't need to
        wait for the cycle to end. Fires once per cycle; the final classification
        at the end stays authoritative (and may still down-rate an over-long /
        over-energy dispense to hot water).
        """
        if not self.active or self.brew_confirmed:
            return
        th = self.thresholds
        # A brew runs the heater; a flush is pump-only and never crosses the flush
        # power ceiling. Require the heater to have engaged so a flush isn't
        # confirmed as a brew.
        if self.max_power_w < th.flush_max_power_w:
            return
        if self.pump_run_s >= th.brew_min_pump_seconds or self.pump_chops >= th.brew_min_pump_chops:
            self.brew_confirmed = True
            # A confirmed brew means the machine is already hot -> mark it ready now,
            # rather than waiting for the cycle to finish.
            self._mark_heated()
            _LOGGER.info(
                "Coffee brew confirmed early (pump_run=%.1fs, chops=%d)",
                self.pump_run_s,
                self.pump_chops,
            )

    def _in_pump_band(self, power: float | None, current: float | None, pf: float | None) -> bool:
        """Is this sample the inductive pump's heater-off-gap floor?

        Power in the pump band is necessary but not sufficient: a cold heat-up's
        bang-bang heater switching throws off ramp transients that also land in
        the band. The pump has a distinct steady signature (low current, moderate
        pf ~0.6); transients are incoherent at 1 Hz (heater-level current or a pf
        far from 0.6). Gate on current+pf to keep only the real pump. Falls back
        to the power band alone when the feed has no current/pf.
        """
        th = self.thresholds
        if power is None or not (th.pump_floor_min_w <= power <= th.pump_floor_max_w):
            return False
        if current is None or pf is None:
            return True
        return th.pump_i_min <= current <= th.pump_i_max and th.pump_pf_min <= pf <= th.pump_pf_max

    @callback
    def _record_sample(
        self, now: datetime, power: float | None, current: float | None, voltage: float | None
    ) -> None:
        """Keep a rolling pre-roll buffer; collect samples while a cycle runs."""
        if power is None:
            return
        sample = (now, power, current, voltage)
        self._preroll.append(sample)
        if self.active and self.debug_recording:
            self._samples.append(sample)

    @callback
    def _evaluate_power(self, power: float | None) -> None:
        if power is None:
            return

        th = self.thresholds
        self.max_power_w = max(self.max_power_w, power) if self.active else self.max_power_w

        if self.active:
            # Count high<->low transitions: the pump repeatedly chops the heater
            # during a brew (many crossings); heating/steam stay high (few).
            is_high = power > th.transition_high_w
            if is_high != self._was_high:
                self.transitions += 1
                self._was_high = is_high

            # Pump "chops": a heater-off gap that held pump floor and is then
            # closed by the heater returning (high -> pump band -> high) is a
            # genuine mid-cycle pump stroke. An end-of-cycle ramp (high -> pump ->
            # zero, never back to high) is NOT counted, so steam — whose only
            # in-band sample is that closing ramp — scores zero chops.
            if is_high:
                if self._gap_after_high and self._gap_had_pump:
                    self.pump_chops += 1
                self._gap_after_high = True
                self._gap_had_pump = False
            elif self._gap_after_high and self._in_pump_band(
                power, self.current_i, self.current_pf
            ):
                self._gap_had_pump = True

            if th.signature_min_w <= power <= th.signature_max_w:
                self._mark_signature_band_entered()
                self._schedule_signature()
            else:
                self._record_signature_band_exit()
                self._cancel_signature_timer()

            if power < th.idle_threshold_w:
                self._schedule_idle_finish()
            else:
                self._cancel_idle_timer()
            return

        # --- not active: decide whether to start a candidate cycle ---
        now = self._last_power_changed_at
        # Count pump strokes within a rolling window. A flush is pump-only and its
        # vibratory pump pulses to ~0 W between strokes, so it is "several gated
        # pump-band samples within a few seconds", not continuous power. (Heater
        # ramp transients are rejected by the pump gate, so they don't count.)
        if (
            now is not None
            and self._last_pump_at is not None
            and (now - self._last_pump_at).total_seconds() > th.pump_window_seconds
        ):
            self._pump_strokes = 0
        if self._in_pump_band(power, self.current_i, self.current_pf):
            self._pump_strokes += 1
            self._last_pump_at = now

        flush_candidate = self._pump_strokes >= th.flush_start_strokes
        heater_candidate = power >= th.start_threshold_w

        if self.in_cooldown:
            # The previous cycle already ended (idle was confirmed), so a fresh
            # heater cycle or a pump-only flush here is genuine new activity, not
            # the tail — let it start. This is what lets a brew right after a
            # heat-up / steam be caught instead of swallowed by the cooldown. (A
            # tail can't phantom-start: post-idle power is ~0, and the keep-warm
            # pulse is below the start threshold.)
            if flush_candidate:
                self._start_cycle()
            elif heater_candidate:
                self._schedule_start()
            else:
                self._cancel_start_timer()
            return

        # A heater cycle (brew/steam/heat-up) is continuous high power -> confirm it
        # held for start_confirm_seconds. A flush can't be confirmed that way (it
        # pulses), so start it as soon as enough pump strokes have accumulated.
        if heater_candidate:
            self._schedule_start()
        elif flush_candidate:
            self._cancel_start_timer()
            self._start_cycle()
        else:
            self._cancel_start_timer()

    @callback
    def _schedule_start(self) -> None:
        if self._start_cancel is not None:
            return
        delay = self.thresholds.start_confirm_seconds
        self._start_cancel = async_call_later(self.hass, delay, self._async_confirm_start)

    @callback
    def _async_confirm_start(self, _now) -> None:
        # Heater-cycle confirm: power must still be above the start threshold after
        # start_confirm_seconds. (Flushes don't use this path — they start directly
        # from the pump-stroke count, since their pulsing power can't be confirmed
        # by a sustained-power check.)
        self._start_cancel = None
        power = self.current_power_w
        if self.active or power is None or power < self.thresholds.start_threshold_w:
            return
        self._start_cycle()

    @callback
    def _start_cycle(self) -> None:
        now = dt_util.utcnow()
        # How long was the machine idle before this cycle? Short => warm (a plateau
        # is a brew); long => cold (a plateau is the warm-up). None on first cycle.
        self.idle_before_s = (
            (now - self._last_activity_end).total_seconds()
            if self._last_activity_end is not None
            else None
        )
        self.active = True
        self.started_at = now
        self.ended_at = None
        self.signature_seen = False
        self.signature_seconds = 0.0
        self.signature_started_after_s = None
        self.max_power_w = float(self.current_power_w or 0.0)
        self.transitions = 0
        self.max_high_run_s = 0.0
        self.low_power_seconds = 0.0
        self.pump_run_s = 0.0
        self.pump_chops = 0
        self._gap_after_high = False
        self._gap_had_pump = False
        self.brew_confirmed = False
        self._pump_strokes = 0
        self._cur_high_run_s = 0.0
        self._was_high = False
        self.start_energy_kwh = self._energy_kwh()
        self._last_power_changed_at = dt_util.utcnow()
        self._signature_band_started_at = None
        self._cooldown_until = None
        # Seed features from the pre-roll so a brew's pre-infusion pump (which fires
        # before the start is confirmed, and is consumed as the start trigger) is
        # counted — otherwise a saturated double whose only pump signal is the
        # pre-infusion reads as steam.
        self._seed_features_from_preroll(now)
        # Seed recording from the last 60 s of pre-roll so the low-power onset ramp
        # is captured without dragging in the previous cycle (keeps trace files clean).
        if self.debug_recording:
            cutoff = now - timedelta(seconds=60)
            self._samples = [s for s in self._preroll if s[0] >= cutoff]
        _LOGGER.info("Coffee cycle started at %.1f W", self.max_power_w)
        self._async_notify()

    @callback
    def _seed_features_from_preroll(self, start: datetime) -> None:
        """Replay recent pre-roll samples into the feature accumulators at start.

        Mirrors the live accumulation (``_accumulate_features`` + the transition/
        chop logic in ``_evaluate_power``) over the window just before the cycle
        began, so pre-infusion pump strokes are counted. Bounded at the previous
        cycle's end so it can't pull in an earlier cycle's tail.
        """
        th = self.thresholds
        cutoff = start - timedelta(seconds=th.preroll_feature_seconds)
        if self._last_activity_end is not None and self._last_activity_end > cutoff:
            cutoff = self._last_activity_end
        samples = [s for s in self._preroll if cutoff <= s[0] <= start]
        prev: tuple[datetime, float, float | None, float | None] | None = None
        first_active: datetime | None = None
        for now, power, current, voltage in samples:
            pf = _derive_pf(power, current, voltage)
            # The real cycle began at the first non-idle sample in the window (the
            # pre-infusion pump often precedes the heater start-confirm by several
            # seconds). Back-date started_at to it so duration reflects the actual
            # cycle instead of being clipped by the confirm delay.
            if first_active is None and power >= th.idle_threshold_w:
                first_active = now
            if prev is not None:
                p_now, p_power, p_i, p_v = prev
                dt = (now - p_now).total_seconds()
                if dt > 0:
                    if p_power < th.low_power_w:
                        self.low_power_seconds += dt
                    if self._in_pump_band(p_power, p_i, _derive_pf(p_power, p_i, p_v)):
                        self.pump_run_s += dt
                    if p_power > th.high_power_w:
                        self._cur_high_run_s += dt
                        self.max_high_run_s = max(self.max_high_run_s, self._cur_high_run_s)
                    else:
                        self._cur_high_run_s = 0.0
            is_high = power > th.transition_high_w
            if is_high != self._was_high:
                self.transitions += 1
                self._was_high = is_high
            if is_high:
                if self._gap_after_high and self._gap_had_pump:
                    self.pump_chops += 1
                self._gap_after_high = True
                self._gap_had_pump = False
            elif self._gap_after_high and self._in_pump_band(power, current, pf):
                self._gap_had_pump = True
            self.max_power_w = max(self.max_power_w, power)
            prev = (now, power, current, voltage)
        if (
            first_active is not None
            and self.started_at is not None
            and first_active < self.started_at
        ):
            self.started_at = first_active

    @callback
    def _schedule_signature(self) -> None:
        if self.signature_seen or self._signature_cancel is not None:
            return
        self._signature_cancel = async_call_later(
            self.hass,
            self.thresholds.signature_confirm_seconds,
            self._async_confirm_signature,
        )

    @callback
    def _async_confirm_signature(self, _now) -> None:
        self._signature_cancel = None
        power = self.current_power_w
        th = self.thresholds
        if self.active and power is not None and th.signature_min_w <= power <= th.signature_max_w:
            self.signature_seen = True
            self._mark_signature_band_entered()
            _LOGGER.debug("Coffee brew signature detected at %.1f W", power)
            self._async_notify()

    @callback
    def _mark_signature_band_entered(self) -> None:
        if self._signature_band_started_at is not None:
            return
        now = dt_util.utcnow()
        self._signature_band_started_at = self._last_power_changed_at or now
        if self.signature_started_after_s is None and self.started_at is not None:
            self.signature_started_after_s = max(
                0.0,
                (self._signature_band_started_at - self.started_at).total_seconds(),
            )

    @callback
    def _record_signature_band_exit(self) -> None:
        if self._signature_band_started_at is None:
            return
        now = dt_util.utcnow()
        self.signature_seconds += max(0.0, (now - self._signature_band_started_at).total_seconds())
        self._signature_band_started_at = None

    @callback
    def _record_power_interval(self, now: datetime) -> None:
        if self._signature_band_started_at is None:
            return
        self.signature_seconds += max(0.0, (now - self._signature_band_started_at).total_seconds())
        self._signature_band_started_at = now

    @callback
    def _accumulate_features(self, now: datetime) -> None:
        """Accumulate power-shape features over the interval just ended.

        The interval [last change, now] was held at the previous power
        (``self.current_power_w``), so call this before reassigning it.
        """
        if not self.active or self._last_power_changed_at is None:
            return
        power = self.current_power_w
        if power is None:
            return
        dt = (now - self._last_power_changed_at).total_seconds()
        if dt <= 0:
            return
        th = self.thresholds
        if power < th.low_power_w:
            self.low_power_seconds += dt
        # Pump floor: a low non-zero band (heater off, pump pushing water), gated
        # on the pump's current+pf signature so heater ramp transients don't count.
        # Present during a brew/hot-water, absent during steam/heat-up.
        if self._in_pump_band(power, self.current_i, self.current_pf):
            self.pump_run_s += dt
        if power > th.high_power_w:
            self._cur_high_run_s += dt
            self.max_high_run_s = max(self.max_high_run_s, self._cur_high_run_s)
        else:
            self._cur_high_run_s = 0.0

    @callback
    def _schedule_idle_finish(self) -> None:
        if self._idle_cancel is not None:
            return
        self._idle_cancel = async_call_later(
            self.hass,
            self.thresholds.idle_confirm_seconds,
            self._async_confirm_idle,
        )

    @callback
    def _async_confirm_idle(self, _now) -> None:
        self._idle_cancel = None
        power = self.current_power_w
        if not self.active or power is None or power >= self.thresholds.idle_threshold_w:
            return
        self._finish_cycle()

    @callback
    def _finish_cycle(self) -> None:
        if self.started_at is None:
            self.active = False
            return

        ended_at = dt_util.utcnow()
        self._record_signature_band_exit()
        self._accumulate_features(ended_at)
        duration_s = (ended_at - self.started_at).total_seconds()
        energy_wh = self._energy_delta_wh()
        classification, reason = self._classify(duration_s, energy_wh)

        # Cycle duration includes the idle-confirmation tail. These are calibrated
        # estimates, not flow-meter readings; heat-up alone consumes no water.
        dispense_s = max(0.0, duration_s - self.thresholds.idle_confirm_seconds)
        if classification == "brew":
            self.last_water_ml = dispense_s * self.brew_water_ml_per_second
        elif classification == "flush":
            self.last_water_ml = self.pump_run_s * PARAMS["flush_water_ml_per_second"]
        elif classification == "steam":
            rate = (
                "flush_water_ml_per_second" if self.pump_run_s > 0 else "steam_water_ml_per_second"
            )
            self.last_water_ml = dispense_s * PARAMS[rate]
        else:
            self.last_water_ml = 0.0
        if self.maintenance.last_descaled_at is not None and not self.descaling_recording:
            self.maintenance.brews += int(classification == "brew")
            self.maintenance.water_ml += self.last_water_ml
        self.water_used_ml += self.last_water_ml
        self.water_since_refill_ml += self.last_water_ml

        self.last_result = CycleResult(
            classification=classification,
            started_at=self.started_at,
            ended_at=ended_at,
            duration_s=duration_s,
            energy_wh=energy_wh,
            max_power_w=self.max_power_w,
            transitions=self.transitions,
            max_high_run_s=self.max_high_run_s,
            low_power_seconds=self.low_power_seconds,
            pump_run_s=self.pump_run_s,
            pump_chops=self.pump_chops,
            signature_seen=self.signature_seen,
            signature_seconds=self.signature_seconds,
            signature_started_after_s=self.signature_started_after_s,
            reason=reason,
        )
        self.active = False
        self.ended_at = ended_at
        self._last_activity_end = ended_at
        self._cancel_all_timers()
        self._cooldown_until = ended_at + timedelta(seconds=self.thresholds.cooldown_seconds)

        if classification == "brew":
            self._roll_today()
            self.today_count += 1
            self.total_brews += 1
            self.last_brew_at = ended_at

        # The heater fired this cycle (brew / steam / heat-up; not a pump-only
        # flush) -> the machine is now hot. Mark/refresh "ready".
        if self.max_power_w >= self.thresholds.flush_max_power_w:
            self._mark_heated()

        if self.debug_recording and self._samples:
            self._dump_trace(self.last_result)
        self._samples = []

        _LOGGER.info(
            "Coffee cycle finished: %s (%s, %.0fs, %sWh)",
            classification,
            reason,
            duration_s,
            f"{energy_wh:.2f}" if energy_wh is not None else "unknown",
        )
        self._async_notify()

        # If a legitimate back-to-back brew starts during cooldown and remains
        # high through cooldown expiry, start it explicitly; state triggers do
        # not re-fire while already above threshold.
        async_call_later(
            self.hass, self.thresholds.cooldown_seconds, self._async_recheck_after_cooldown
        )

    @callback
    def _async_recheck_after_cooldown(self, _now) -> None:
        self._cooldown_until = None
        if not self.active:
            self._evaluate_power(self.current_power_w)
        self._async_notify()

    @callback
    def _dump_trace(self, result: CycleResult | None) -> None:
        """Write the captured cycle's full power curve to a JSON file.

        For tuning misclassifications: the samples include the pre-start onset
        ramp, the per-second power, the resulting features/classification, and the
        thresholds in effect. Same shape as docs/power-traces.
        """
        if result is None or not self._samples:
            return
        t0 = self._samples[0][0]
        th = self.thresholds
        data = {
            "captured": result.ended_at.isoformat(),
            "classification": result.classification,
            "reason": result.reason,
            "duration_s": round(result.duration_s, 1),
            "energy_wh": result.energy_wh,
            "features": {
                "max_power_w": round(result.max_power_w),
                "transitions": result.transitions,
                "max_high_run_s": round(result.max_high_run_s, 1),
                "low_power_seconds": round(result.low_power_seconds, 1),
                "pump_run_s": round(result.pump_run_s, 1),
                "pump_chops": result.pump_chops,
            },
            "thresholds": {
                "flush_max_power_w": th.flush_max_power_w,
                "high_power_w": th.high_power_w,
                "transition_high_w": th.transition_high_w,
                "sustained_heat_run_seconds": th.sustained_heat_run_seconds,
                "brew_min_transitions": th.brew_min_transitions,
                "brew_min_peak_w": th.brew_min_peak_w,
                "pump_floor_min_w": th.pump_floor_min_w,
                "pump_floor_max_w": th.pump_floor_max_w,
                "brew_min_pump_seconds": th.brew_min_pump_seconds,
                "brew_min_pump_chops": th.brew_min_pump_chops,
                "pump_i_min": th.pump_i_min,
                "pump_i_max": th.pump_i_max,
                "pump_pf_min": th.pump_pf_min,
                "pump_pf_max": th.pump_pf_max,
                "start_threshold_w": th.start_threshold_w,
                "idle_confirm_seconds": th.idle_confirm_seconds,
            },
            "samples": [_sample_dict(t0, t, w, i, v) for (t, w, i, v) in self._samples],
        }
        fname = f"{result.ended_at.strftime('%Y%m%dT%H%M%S')}_{result.classification}.json"
        path = Path(self.hass.config.path("delonghi_dedica_traces")) / fname
        self.hass.async_add_executor_job(_write_json, path, data)
        _LOGGER.info("Coffee cycle trace written: %s", path)

    def _classify(self, duration_s: float, energy_wh: float | None) -> tuple[str, str]:
        return classify_cycle(
            self.thresholds,
            duration_s=duration_s,
            energy_wh=energy_wh,
            max_power_w=self.max_power_w,
            transitions=self.transitions,
            max_high_run_s=self.max_high_run_s,
            idle_before_s=self.idle_before_s,
            pump_run_s=self.pump_run_s,
            pump_chops=self.pump_chops,
        )

    def _energy_kwh(self) -> float | None:
        entity_id = self.config_entry.data.get(CONF_ENERGY_SENSOR)
        if not entity_id:
            return None
        return _as_float(self.hass.states.get(entity_id))

    def _energy_delta_wh(self) -> float | None:
        start = self.start_energy_kwh
        current = self._energy_kwh()
        if start is None or current is None:
            return None
        return max(0.0, (current - start) * 1000)

    @callback
    def _roll_today(self) -> None:
        today = dt_util.now().date()
        if today != self.today:
            self.today = today
            self.today_count = 0

    @callback
    def _cancel_all_timers(self) -> None:
        self._cancel_start_timer()
        self._cancel_idle_timer()
        self._cancel_signature_timer()

    @callback
    def _cancel_start_timer(self) -> None:
        if self._start_cancel is not None:
            self._start_cancel()
            self._start_cancel = None

    @callback
    def _cancel_idle_timer(self) -> None:
        if self._idle_cancel is not None:
            self._idle_cancel()
            self._idle_cancel = None

    @callback
    def _cancel_signature_timer(self) -> None:
        if self._signature_cancel is not None:
            self._signature_cancel()
            self._signature_cancel = None

    @callback
    def _mark_heated(self) -> None:
        """A heater-engaged cycle finished -> the machine is up to temperature.

        Set/refresh "ready" and (re)arm the timer that clears it after
        ready_timeout_seconds of no further heater activity.
        """
        self.last_heater_at = dt_util.utcnow()
        self.ready = True
        self._arm_ready_timer(self.thresholds.ready_timeout_seconds)

    @callback
    def _arm_ready_timer(self, delay: float) -> None:
        self._cancel_ready_timer()
        if delay <= 0:
            self.ready = False
            return
        self._ready_cancel = async_call_later(self.hass, delay, self._async_ready_timeout)

    @callback
    def _async_ready_timeout(self, _now) -> None:
        self._ready_cancel = None
        self.ready = False
        self._async_notify()

    @callback
    def _cancel_ready_timer(self) -> None:
        if self._ready_cancel is not None:
            self._ready_cancel()
            self._ready_cancel = None

    def restore_state(
        self,
        *,
        active: bool,
        started_at: datetime | None,
        start_energy_kwh: float | None,
        signature_seen: bool,
        max_power_w: float,
        signature_seconds: float,
        signature_started_after_s: float | None,
        today_count: int,
        total_brews: int,
        today: str | None,
        last_result: CycleResult | None,
        last_heater_at: datetime | None = None,
        last_brew_at: datetime | None = None,
    ) -> None:
        """Restore tracker state from entity attributes."""
        self.active = active
        self.started_at = started_at
        self.start_energy_kwh = start_energy_kwh
        self.signature_seen = signature_seen
        self.signature_seconds = signature_seconds
        self.signature_started_after_s = signature_started_after_s
        self.max_power_w = max_power_w
        self.today_count = today_count
        self.total_brews = total_brews
        # Seed from last_result if not persisted yet (first run after upgrade).
        if last_brew_at is not None:
            self.last_brew_at = last_brew_at
        elif last_result is not None and last_result.classification == "brew":
            self.last_brew_at = last_result.ended_at
        if today:
            self.today = datetime.fromisoformat(today).date()
        self.last_result = last_result
        # Restore warm/cold baseline so the first cycle after a restart isn't
        # wrongly treated as a cold start.
        if last_result is not None:
            self._last_activity_end = last_result.ended_at
        # Restore "ready": if the machine was heated recently enough, keep it ready
        # and re-arm the timer for the remaining time.
        self.last_heater_at = last_heater_at
        if last_heater_at is not None:
            elapsed = (dt_util.utcnow() - last_heater_at).total_seconds()
            remaining = self.thresholds.ready_timeout_seconds - elapsed
            if remaining > 0:
                self.ready = True
                self._arm_ready_timer(remaining)


def _as_float(state: State | None) -> float | None:
    if state is None or state.state in ("unknown", "unavailable"):
        return None
    try:
        return float(state.state)
    except (TypeError, ValueError):
        return None


def _state_time(state: State) -> datetime:
    """Return the best timestamp for interval accounting."""
    changed = state.last_updated
    if changed.tzinfo is None:
        return dt_util.as_utc(changed)
    return changed.astimezone(UTC)


def _as_opt_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _derive_pf(w: float | None, i: float | None, v: float | None) -> float | None:
    """Derived power factor = active / apparent = w / (v*i).

    ~1 for the resistive heater, ~0.6 for the inductive pump alone, and incoherent
    (far from either) for a 1 Hz sample caught mid heater-switch. The signal that
    tells a real pump-floor sample from a heater ramp transient.
    """
    if w is None or not i or not v or i <= 0 or v <= 0:
        return None
    return round(w / (v * i), 3)


def _sample_dict(t0: datetime, t: datetime, w: float, i: float | None, v: float | None) -> dict:
    """One trace sample: time, power, current, and derived power factor."""
    return {"t": round((t - t0).total_seconds(), 1), "w": w, "i": i, "pf": _derive_pf(w, i, v)}


def _write_json(path: Path, data: dict) -> None:
    """Write a debug trace file and prune old ones (runs in the executor)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    # Keep only the newest MAX_TRACE_FILES; filenames are timestamp-sorted.
    traces = sorted(path.parent.glob("*.json"))
    for stale in traces[:-MAX_TRACE_FILES]:
        try:
            stale.unlink()
        except OSError:  # pragma: no cover - best effort
            pass


def _load_maintenance_seed(path: Path, entry_id: str) -> dict:
    """Optional one-time baseline captured before installing maintenance tracking."""
    if not path.exists():
        return {}
    try:
        seed = json.loads(path.read_text(encoding="utf-8")).get(entry_id, {})
        started = datetime.fromisoformat(seed["last_descaled_at"])
        if started.tzinfo is None:
            raise ValueError("maintenance baseline needs a timezone")
        if float(seed["water_used_baseline_ml"]) < 0 or int(seed["total_brews_baseline"]) < 0:
            raise ValueError("negative baseline")
        return seed
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        _LOGGER.warning("Invalid DeLonghi maintenance baseline; ignoring it")
        return {}
