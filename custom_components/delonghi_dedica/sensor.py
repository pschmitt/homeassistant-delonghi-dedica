"""Sensors for De'Longhi Dedica."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    EntityCategory,
    UnitOfEnergy,
    UnitOfMass,
    UnitOfPower,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import CONF_POWER_SWITCH, DOMAIN
from .entity import CoffeeCycleEntity, GrinderEntity
from .grinder import GrinderTracker
from .parameters import PARAMS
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
            StateSensor(tracker),
            *[MaintenanceSensor(tracker, key, name) for key, name in MAINTENANCE_SENSORS.items()],
            LastClassificationSensor(tracker),
            LastBrewTimeSensor(tracker),
            LastDurationSensor(tracker),
            LastEnergySensor(tracker),
            CoffeesTodaySensor(tracker),
            TotalBrewsSensor(tracker),
            WaterEstimateSensor(tracker, "water_used", "Estimated water used"),
            WaterEstimateSensor(tracker, "tank_remaining", "Estimated tank remaining"),
            WaterEstimateSensor(tracker, "last_water", "Last estimated water use"),
            # diagnostics: the features the classifier decided on (handy for tuning)
            LastMaxPowerSensor(tracker),
            LastTransitionsSensor(tracker),
            LastHighRunSensor(tracker),
            LastPumpRunSensor(tracker),
            LastPumpChopsSensor(tracker),
            LastReasonSensor(tracker),
            # grinder (its own device)
            GrinderLastRunSensor(grinder),
            GrinderLastDurationSensor(grinder),
            GrinderLastEnergySensor(grinder),
            GrinderTodaySensor(grinder),
            GrinderTotalSensor(grinder),
            BeanEstimateSensor(grinder, "beans_used", "Estimated beans used"),
            BeanEstimateSensor(grinder, "beans_remaining", "Estimated beans remaining"),
            BeanEstimateSensor(grinder, "last_beans", "Last estimated dose"),
        ]
    )


class _CoffeeSensor(CoffeeCycleEntity, SensorEntity):
    def __init__(self, tracker: CoffeeCycleTracker, key: str, name: str) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_translation_key = key


class StateSensor(_CoffeeSensor):
    _attr_icon = "mdi:coffee-maker-check"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "state", "State")

    @property
    def native_value(self) -> str:
        if self.tracker.active:
            # Once the pump rule is met mid-cycle we already know it's a brew.
            return "brewing" if self.tracker.brew_confirmed else "active"
        if self.tracker.in_cooldown:
            return "cooldown"
        return "idle"

    @property
    def extra_state_attributes(self) -> dict:
        # For the card: the switch the machine hangs on (power toggle)
        return {"power_switch": self.tracker.config_entry.data.get(CONF_POWER_SWITCH)}


class LastClassificationSensor(_CoffeeSensor):
    _attr_icon = "mdi:tag-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_classification", "Last classification")

    @property
    def native_value(self) -> str | None:
        return self.tracker.last_result.classification if self.tracker.last_result else None

    @property
    def extra_state_attributes(self) -> dict:
        result = self.tracker.last_result
        if result is None:
            return {}
        return {
            "reason": result.reason,
            "max_power_w": result.max_power_w,
            "transitions": result.transitions,
            "max_high_run_s": result.max_high_run_s,
            "low_power_seconds": result.low_power_seconds,
            "pump_run_s": result.pump_run_s,
            "pump_chops": result.pump_chops,
        }


class LastDurationSensor(_CoffeeSensor):
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:timer-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_duration", "Last duration")

    @property
    def native_value(self) -> float | None:
        return round(self.tracker.last_result.duration_s, 1) if self.tracker.last_result else None


class LastEnergySensor(_CoffeeSensor):
    _attr_native_unit_of_measurement = UnitOfEnergy.WATT_HOUR
    _attr_icon = "mdi:lightning-bolt-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_energy", "Last energy")

    @property
    def native_value(self) -> float | None:
        result = self.tracker.last_result
        return round(result.energy_wh, 3) if result and result.energy_wh is not None else None


class CoffeesTodaySensor(_CoffeeSensor):
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:coffee-to-go"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "coffees_today", "Coffees today")

    @property
    def native_value(self) -> int:
        return self.tracker.today_count


class TotalBrewsSensor(_CoffeeSensor):
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:counter"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "total_brews", "Total brews")

    @property
    def native_value(self) -> int:
        return self.tracker.total_brews


# --- diagnostics: the power-shape features behind the last classification ---


class LastMaxPowerSensor(_CoffeeSensor):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:flash"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_max_power", "Last peak power")

    @property
    def native_value(self) -> float | None:
        result = self.tracker.last_result
        return round(result.max_power_w) if result else None


class LastTransitionsSensor(_CoffeeSensor):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:sine-wave"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_transitions", "Last transitions")

    @property
    def native_value(self) -> int | None:
        result = self.tracker.last_result
        return result.transitions if result else None


class LastHighRunSensor(_CoffeeSensor):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:chart-bell-curve-cumulative"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_high_run", "Last sustained heating")

    @property
    def native_value(self) -> float | None:
        result = self.tracker.last_result
        return round(result.max_high_run_s, 1) if result else None


class LastPumpRunSensor(_CoffeeSensor):
    """Seconds the pump ran (heater-off-gap floor) — the brew-vs-steam signal."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:water-pump"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_pump_run", "Last pump run")

    @property
    def native_value(self) -> float | None:
        result = self.tracker.last_result
        return round(result.pump_run_s, 1) if result else None


class LastPumpChopsSensor(_CoffeeSensor):
    """Mid-cycle pump strokes (high -> pump floor -> high) — rescues saturated doubles."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:water-pump-off"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_pump_chops", "Last pump chops")

    @property
    def native_value(self) -> int | None:
        result = self.tracker.last_result
        return result.pump_chops if result else None


class LastReasonSensor(_CoffeeSensor):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:information-outline"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_reason", "Last reason")

    @property
    def native_value(self) -> str | None:
        result = self.tracker.last_result
        return result.reason if result else None


class LastBrewTimeSensor(_CoffeeSensor):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:clock-outline"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_brew_at", "Last brew")

    @property
    def native_value(self):
        return self.tracker.last_brew_at


# --- coffee grinder (its own device) ---


class _GrinderSensor(GrinderEntity, SensorEntity):
    def __init__(self, tracker: GrinderTracker, key: str, name: str) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_grinder_{key}"
        self._attr_name = name
        self._attr_translation_key = f"grinder_{key}"


class GrinderLastRunSensor(_GrinderSensor):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:coffee-maker"

    def __init__(self, tracker: GrinderTracker) -> None:
        super().__init__(tracker, "last_run", "Last grind")

    @property
    def native_value(self):
        result = self.tracker.last_result
        return result.ended_at if result else None


class GrinderLastDurationSensor(_GrinderSensor):
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:timer-outline"

    def __init__(self, tracker: GrinderTracker) -> None:
        super().__init__(tracker, "last_duration", "Last duration")

    @property
    def native_value(self) -> float | None:
        result = self.tracker.last_result
        return round(result.duration_s, 1) if result else None


class GrinderLastEnergySensor(_GrinderSensor):
    _attr_native_unit_of_measurement = UnitOfEnergy.WATT_HOUR
    _attr_icon = "mdi:lightning-bolt-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, tracker: GrinderTracker) -> None:
        super().__init__(tracker, "last_energy", "Last energy")

    @property
    def native_value(self) -> float | None:
        result = self.tracker.last_result
        return round(result.energy_wh, 3) if result and result.energy_wh is not None else None


class GrinderTodaySensor(_GrinderSensor):
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:coffee-to-go"

    def __init__(self, tracker: GrinderTracker) -> None:
        super().__init__(tracker, "grinds_today", "Grinds today")

    @property
    def native_value(self) -> int:
        return self.tracker.grinds_today


class GrinderTotalSensor(_GrinderSensor):
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:counter"

    def __init__(self, tracker: GrinderTracker) -> None:
        super().__init__(tracker, "total_grinds", "Total grinds")

    @property
    def native_value(self) -> int:
        return self.tracker.total_grinds


class WaterEstimateSensor(_CoffeeSensor):
    """Calibrated water estimates, updated after each completed cycle."""

    _attr_native_unit_of_measurement = "mL"
    _attr_device_class = SensorDeviceClass.VOLUME
    _attr_icon = "mdi:water"

    def __init__(self, tracker: CoffeeCycleTracker, key: str, name: str) -> None:
        super().__init__(tracker, key, name)
        self._key = key
        self._attr_state_class = (
            SensorStateClass.TOTAL_INCREASING
            if key == "water_used"
            else SensorStateClass.MEASUREMENT
        )

    @property
    def native_value(self) -> float | None:
        value = {
            "water_used": self.tracker.water_used_ml,
            "tank_remaining": self.tracker.tank_remaining_ml,
            "last_water": self.tracker.last_water_ml,
        }[self._key]
        return round(value, 1) if value is not None else None

    @property
    def extra_state_attributes(self) -> dict:
        attrs = {"estimated": True, "updates": "after_completed_cycle"}
        if self._key == "tank_remaining":
            attrs["capacity_ml"] = PARAMS["tank_capacity_ml"]
        return attrs


MAINTENANCE_SENSORS = {
    "last_descaled": "Last descaled",
    "brews_since_descaling": "Brews since descaling",
    "water_since_descaling": "Estimated water since descaling",
    "pump_since_descaling": "Observed pump time since descaling",
    "brews_until_descaling": "Estimated brews until descale warning",
    "next_descaling": "Estimated next descale warning",
}


class MaintenanceSensor(_CoffeeSensor):
    """Usage since confirmed maintenance and a forecast learned from LED reports."""

    _attr_icon = "mdi:coffee-maker-check"

    def __init__(self, tracker: CoffeeCycleTracker, key: str, name: str) -> None:
        super().__init__(tracker, key, name)
        self._key = key
        if key in ("last_descaled", "next_descaling"):
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        elif key == "water_since_descaling":
            self._attr_native_unit_of_measurement = "mL"
            self._attr_device_class = SensorDeviceClass.VOLUME
        elif key == "pump_since_descaling":
            self._attr_native_unit_of_measurement = UnitOfTime.SECONDS
            self._attr_device_class = SensorDeviceClass.DURATION

    @property
    def native_value(self):
        h = self.tracker.maintenance
        if h.last_descaled_at is None:
            return None
        return {
            "last_descaled": dt_util.parse_datetime(h.last_descaled_at),
            "brews_since_descaling": h.brews,
            "water_since_descaling": round(h.water_ml, 1),
            "pump_since_descaling": round(h.pump_seconds, 1),
            "brews_until_descaling": h.brews_remaining,
            "next_descaling": h.expected_warning_at(dt_util.utcnow()),
        }[self._key]

    @property
    def extra_state_attributes(self) -> dict:
        h = self.tracker.maintenance
        return {
            "learned_intervals": len(h.matching_observations),
            "forecast_status": "learning" if not h.matching_observations else "estimated",
            "water_source": h.water_source,
            "hardness_setting": h.hardness_setting,
            "warning_seen_at": h.warning_seen_at,
            "pump_tracking_started_at": h.pump_tracking_started_at,
            "pump_time_is_partial": True,
        }


class BeanEstimateSensor(_GrinderSensor):
    """Bean estimates from grind time, updated after each completed grind."""

    _attr_native_unit_of_measurement = UnitOfMass.GRAMS
    _attr_device_class = SensorDeviceClass.WEIGHT
    _attr_icon = "mdi:seed-outline"

    def __init__(self, tracker: GrinderTracker, key: str, name: str) -> None:
        super().__init__(tracker, key, name)
        self._key = key
        self._attr_state_class = (
            SensorStateClass.TOTAL_INCREASING
            if key == "beans_used"
            else SensorStateClass.MEASUREMENT
        )

    @property
    def native_value(self) -> float | None:
        value = {
            "beans_used": self.tracker.beans_used_g,
            "beans_remaining": self.tracker.beans_remaining_g,
            "last_beans": self.tracker.last_beans_g,
        }[self._key]
        return round(value, 1) if value is not None else None

    @property
    def extra_state_attributes(self) -> dict:
        attrs = {"estimated": True, "updates": "after_completed_grind"}
        if self._key == "beans_remaining":
            t = self.tracker
            remaining = t.beans_remaining_g
            attrs.update(
                {
                    "capacity_g": t.bean_hopper_capacity_g,
                    "percent": round(100 * remaining / t.bean_hopper_capacity_g)
                    if remaining is not None and t.bean_hopper_capacity_g
                    else None,
                    "grinds_remaining": t.grinds_remaining,
                    "last_refill_at": t.last_bean_refill_at.isoformat()
                    if t.last_bean_refill_at
                    else None,
                }
            )
        return attrs
