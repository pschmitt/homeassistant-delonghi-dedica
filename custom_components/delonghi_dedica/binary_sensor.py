"""Binary sensors for De'Longhi Dedica."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .entity import CoffeeCycleEntity, GrinderEntity
from .grinder import GrinderTracker
from .maintenance import DescalingHistory
from .models import CycleResult, GrindResult
from .tracker import CoffeeCycleTracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    tracker: CoffeeCycleTracker = hass.data[DOMAIN][entry.entry_id]
    grinder: GrinderTracker = hass.data[DOMAIN][f"{entry.entry_id}_grinder"]
    async_add_entities(
        [
            ActiveBinarySensor(tracker),
            HeatedUpBinarySensor(tracker),
            DescalingSuspectedBinarySensor(tracker),
            WaterLowBinarySensor(tracker),
            GrinderGrindingBinarySensor(grinder),
            BeansLowBinarySensor(grinder),
        ]
    )


class GrinderGrindingBinarySensor(GrinderEntity, RestoreEntity, BinarySensorEntity):
    """Whether the grinder is currently running.

    Also the persistence anchor for the grinder's counters / last run.
    """

    _attr_name = "Grinding"
    _attr_translation_key = "grinding"
    _attr_icon = "mdi:coffee-maker"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, tracker: GrinderTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_grinder_grinding"

    async def async_added_to_hass(self) -> None:
        last_state = await self.async_get_last_state()
        if last_state is not None:
            attrs = last_state.attributes
            self.tracker.restore_state(
                grinds_today=int(attrs.get("grinds_today", 0)),
                total_grinds=int(attrs.get("total_grinds", 0)),
                today=attrs.get("today"),
                last_result=_restore_grind(attrs),
            )
            self.tracker.beans_used_g = float(attrs.get("beans_used_g", 0))
            self.tracker.beans_since_refill_g = float(attrs.get("beans_since_refill_g", 0))
            self.tracker.last_beans_g = attrs.get("last_beans_g")
            self.tracker.last_bean_refill_at = dt_util.parse_datetime(
                attrs.get("last_bean_refill_at") or ""
            )
        await super().async_added_to_hass()

    @property
    def is_on(self) -> bool:
        return self.tracker.grinding

    @property
    def extra_state_attributes(self) -> dict:
        t = self.tracker
        attrs = {
            "grinds_today": t.grinds_today,
            "total_grinds": t.total_grinds,
            "today": t.today.isoformat(),
            "beans_used_g": t.beans_used_g,
            "beans_since_refill_g": t.beans_since_refill_g,
            "last_beans_g": t.last_beans_g,
            "last_bean_refill_at": t.last_bean_refill_at.isoformat()
            if t.last_bean_refill_at
            else None,
        }
        r = t.last_result
        if r is not None:
            attrs.update(
                {
                    "last_started_at": r.started_at.isoformat(),
                    "last_ended_at": r.ended_at.isoformat(),
                    "last_duration_s": r.duration_s,
                    "last_energy_wh": r.energy_wh,
                }
            )
        return attrs


def _restore_grind(attrs: dict) -> GrindResult | None:
    started = dt_util.parse_datetime(attrs.get("last_started_at") or "")
    ended = dt_util.parse_datetime(attrs.get("last_ended_at") or "")
    if started is None or ended is None:
        return None
    return GrindResult(
        started_at=started,
        ended_at=ended,
        duration_s=float(attrs.get("last_duration_s", 0.0)),
        energy_wh=float(attrs["last_energy_wh"])
        if attrs.get("last_energy_wh") is not None
        else None,
    )


class ActiveBinarySensor(CoffeeCycleEntity, RestoreEntity, BinarySensorEntity):
    """Whether a machine cycle is currently in progress.

    On while *any* candidate cycle runs (brew, heat-up, steam, flush) — the type
    is only known once it ends (see the cycle event / last classification).
    """

    _attr_name = "Active"
    _attr_translation_key = "active"
    _attr_icon = "mdi:coffee-maker"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_active"

    async def async_added_to_hass(self) -> None:
        await self._async_restore_tracker()
        await super().async_added_to_hass()

    async def _async_restore_tracker(self) -> None:
        last_state = await self.async_get_last_state()
        if last_state is None:
            return
        attrs = last_state.attributes
        if attrs.get("maintenance"):
            self.tracker.maintenance = DescalingHistory.restore(attrs["maintenance"])
        self.tracker.water_used_ml = float(attrs.get("water_used_ml", 0))
        self.tracker.water_since_refill_ml = float(attrs.get("water_since_refill_ml", 0))
        self.tracker.last_refill_at = dt_util.parse_datetime(attrs.get("last_refill_at") or "")
        self.tracker.last_descaling_suspected_at = dt_util.parse_datetime(
            attrs.get("last_descaling_suspected_at") or ""
        )
        self.tracker.last_water_ml = attrs.get("last_water_ml")
        last_result = _restore_result(attrs)
        self.tracker.restore_state(
            active=last_state.state == "on",
            started_at=dt_util.parse_datetime(attrs["started_at"])
            if attrs.get("started_at")
            else None,
            start_energy_kwh=float(attrs["start_energy_kwh"])
            if attrs.get("start_energy_kwh") is not None
            else None,
            signature_seen=bool(attrs.get("signature_seen", False)),
            max_power_w=float(attrs.get("max_power_w", 0.0)),
            signature_seconds=float(attrs.get("signature_seconds", 0.0)),
            signature_started_after_s=float(attrs["signature_started_after_s"])
            if attrs.get("signature_started_after_s") is not None
            else None,
            today_count=int(attrs.get("today_count", 0)),
            total_brews=int(attrs.get("total_brews", 0)),
            today=attrs.get("today"),
            last_result=last_result,
            last_heater_at=dt_util.parse_datetime(attrs["last_heater_at"])
            if attrs.get("last_heater_at")
            else None,
            last_brew_at=dt_util.parse_datetime(attrs["last_brew_at"])
            if attrs.get("last_brew_at")
            else None,
        )

    @property
    def is_on(self) -> bool:
        return self.tracker.active

    @property
    def extra_state_attributes(self) -> dict:
        result = self.tracker.last_result
        attrs = {
            "maintenance": self.tracker.maintenance.snapshot(),
            "water_used_ml": self.tracker.water_used_ml,
            "water_since_refill_ml": self.tracker.water_since_refill_ml,
            "last_water_ml": self.tracker.last_water_ml,
            "last_refill_at": self.tracker.last_refill_at.isoformat()
            if self.tracker.last_refill_at
            else None,
            "last_descaling_suspected_at": self.tracker.last_descaling_suspected_at.isoformat()
            if self.tracker.last_descaling_suspected_at
            else None,
            "power_w": self.tracker.current_power_w,
            "started_at": self.tracker.started_at.isoformat() if self.tracker.started_at else None,
            "start_energy_kwh": self.tracker.start_energy_kwh,
            "duration_s": self.tracker.current_duration_s,
            "energy_wh": self.tracker.current_energy_wh,
            "max_power_w": self.tracker.max_power_w,
            "transitions": self.tracker.transitions,
            "max_high_run_s": self.tracker.max_high_run_s,
            "low_power_seconds": self.tracker.low_power_seconds,
            "pump_run_s": self.tracker.pump_run_s,
            "pump_chops": self.tracker.pump_chops,
            "brew_confirmed": self.tracker.brew_confirmed,
            "in_cooldown": self.tracker.in_cooldown,
            "cooldown_until": self.tracker.cooldown_until.isoformat()
            if self.tracker.cooldown_until
            else None,
            "today": self.tracker.today.isoformat(),
            "today_count": self.tracker.today_count,
            "total_brews": self.tracker.total_brews,
            "last_heater_at": self.tracker.last_heater_at.isoformat()
            if self.tracker.last_heater_at
            else None,
            "last_brew_at": self.tracker.last_brew_at.isoformat()
            if self.tracker.last_brew_at
            else None,
        }
        if result is not None:
            attrs.update(_result_attrs(result))
        return attrs


class HeatedUpBinarySensor(CoffeeCycleEntity, BinarySensorEntity):
    """Whether the machine is heated up (at brewing temperature).

    On as soon as a brew is confirmed (the machine must be hot), and after any
    heater-engaged cycle (heat-up / steam) finishes; off after
    ``ready_timeout_seconds`` with no further heater activity (the thermoblock
    cools / the machine auto powers off). Lets a "start coffee" automation skip
    toggling the power when the machine is already hot.

    device_class HEAT -> on reads as "Hot", off as "Normal".
    """

    _attr_name = "Heated up"
    _attr_translation_key = "heated_up"
    _attr_device_class = BinarySensorDeviceClass.HEAT
    _attr_icon = "mdi:coffee-maker-check"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker)
        # unique_id kept as the original "_ready" so the existing entity is reused
        # (entity_id renamed to ..._heated_up in the registry); avoids an orphan.
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_ready"

    @property
    def is_on(self) -> bool:
        return self.tracker.ready

    @property
    def extra_state_attributes(self) -> dict:
        last = self.tracker.last_heater_at
        return {"last_heater_at": last.isoformat() if last else None}


def _result_attrs(result: CycleResult) -> dict:
    return {
        "last_classification": result.classification,
        "last_reason": result.reason,
        "last_started_at": result.started_at.isoformat(),
        "last_ended_at": result.ended_at.isoformat(),
        "last_duration_s": result.duration_s,
        "last_energy_wh": result.energy_wh,
        "last_max_power_w": result.max_power_w,
        "last_transitions": result.transitions,
        "last_max_high_run_s": result.max_high_run_s,
        "last_low_power_seconds": result.low_power_seconds,
        "last_pump_run_s": result.pump_run_s,
        "last_pump_chops": result.pump_chops,
        "last_signature_seen": result.signature_seen,
        "last_signature_seconds": result.signature_seconds,
        "last_signature_started_after_s": result.signature_started_after_s,
    }


def _restore_result(attrs: dict) -> CycleResult | None:
    if not attrs.get("last_classification"):
        return None
    started = dt_util.parse_datetime(attrs.get("last_started_at"))
    ended = dt_util.parse_datetime(attrs.get("last_ended_at"))
    if started is None or ended is None:
        return None
    return CycleResult(
        classification=str(attrs.get("last_classification")),
        started_at=started,
        ended_at=ended,
        duration_s=float(attrs.get("last_duration_s", 0.0)),
        energy_wh=float(attrs["last_energy_wh"])
        if attrs.get("last_energy_wh") is not None
        else None,
        max_power_w=float(attrs.get("last_max_power_w", 0.0)),
        transitions=int(attrs.get("last_transitions", 0)),
        max_high_run_s=float(attrs.get("last_max_high_run_s", 0.0)),
        low_power_seconds=float(attrs.get("last_low_power_seconds", 0.0)),
        pump_run_s=float(attrs.get("last_pump_run_s", 0.0)),
        pump_chops=int(attrs.get("last_pump_chops", 0)),
        signature_seen=bool(attrs.get("last_signature_seen", False)),
        signature_seconds=float(attrs.get("last_signature_seconds", 0.0)),
        signature_started_after_s=float(attrs["last_signature_started_after_s"])
        if attrs.get("last_signature_started_after_s") is not None
        else None,
        reason=str(attrs.get("last_reason", "")),
    )


class DescalingSuspectedBinarySensor(CoffeeCycleEntity, BinarySensorEntity):
    """Experimental power-pattern match, not confirmation of descaling."""

    _attr_name = "Descaling suspected"
    _attr_translation_key = "descaling_suspected"
    _attr_icon = "mdi:coffee-maker-outline"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_descaling_suspected"

    @property
    def is_on(self) -> bool:
        return self.tracker.descaling_suspected

    @property
    def extra_state_attributes(self) -> dict:
        last = self.tracker.last_descaling_suspected_at
        return {"experimental": True, "last_suspected_at": last.isoformat() if last else None}


class WaterLowBinarySensor(CoffeeCycleEntity, BinarySensorEntity):
    """Estimated tank level at or below the low-water threshold.

    Unknown until the first confirmed refill (no tank baseline yet).
    """

    _attr_name = "Water low"
    _attr_translation_key = "water_low"
    _attr_icon = "mdi:water-alert"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_water_low"

    @property
    def is_on(self) -> bool | None:
        return self.tracker.water_low

    @property
    def extra_state_attributes(self) -> dict:
        remaining = self.tracker.tank_remaining_ml
        return {
            "estimated": True,
            "tank_remaining_ml": round(remaining, 1) if remaining is not None else None,
            "threshold_ml": self.tracker.low_water_threshold_ml,
        }


class BeansLowBinarySensor(GrinderEntity, BinarySensorEntity):
    """Estimated hopper level at or below the low-beans threshold.

    Unknown until the first confirmed refill (no hopper baseline yet).
    """

    _attr_name = "Beans low"
    _attr_translation_key = "beans_low"
    _attr_icon = "mdi:seed-off-outline"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, tracker: GrinderTracker) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_grinder_beans_low"

    @property
    def is_on(self) -> bool | None:
        return self.tracker.beans_low

    @property
    def extra_state_attributes(self) -> dict:
        remaining = self.tracker.beans_remaining_g
        return {
            "estimated": True,
            "beans_remaining_g": round(remaining, 1) if remaining is not None else None,
            "threshold_g": self.tracker.low_beans_threshold_g,
        }
