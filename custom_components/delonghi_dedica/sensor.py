"""Sensors for De'Longhi Dedica."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfPower, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import CoffeeCycleEntity
from .tracker import CoffeeCycleTracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    tracker: CoffeeCycleTracker = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            StateSensor(tracker),
            LastClassificationSensor(tracker),
            LastDurationSensor(tracker),
            LastEnergySensor(tracker),
            LastShotSizeSensor(tracker),
            CoffeesTodaySensor(tracker),
            SinglesTodaySensor(tracker),
            DoublesTodaySensor(tracker),
            TotalBrewsSensor(tracker),
            # diagnostics: the features the classifier decided on (handy for tuning)
            LastMaxPowerSensor(tracker),
            LastTransitionsSensor(tracker),
            LastHighRunSensor(tracker),
            LastReasonSensor(tracker),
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
            return "active"
        if self.tracker.in_cooldown:
            return "cooldown"
        return "idle"


class LastClassificationSensor(_CoffeeSensor):
    _attr_icon = "mdi:tag-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_classification", "Last classification")

    @property
    def native_value(self) -> str | None:
        result = self.tracker.last_result
        if result is None:
            return None
        # Brews show their size, e.g. "brew (double)".
        if result.classification == "brew" and result.shot_size:
            return f"brew ({result.shot_size})"
        return result.classification

    @property
    def extra_state_attributes(self) -> dict:
        result = self.tracker.last_result
        if result is None:
            return {}
        return {
            "reason": result.reason,
            "shot_size": result.shot_size,
            "max_power_w": result.max_power_w,
            "transitions": result.transitions,
            "max_high_run_s": result.max_high_run_s,
            "low_power_seconds": result.low_power_seconds,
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


class LastShotSizeSensor(_CoffeeSensor):
    _attr_icon = "mdi:cup"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_shot_size", "Last shot size")

    @property
    def native_value(self) -> str | None:
        return self.tracker.last_shot_size


class CoffeesTodaySensor(_CoffeeSensor):
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:coffee-to-go"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "coffees_today", "Coffees today")

    @property
    def native_value(self) -> int:
        return self.tracker.today_count


class SinglesTodaySensor(_CoffeeSensor):
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:cup-outline"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "singles_today", "Singles today")

    @property
    def native_value(self) -> int:
        return self.tracker.singles_today


class DoublesTodaySensor(_CoffeeSensor):
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:cup"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "doubles_today", "Doubles today")

    @property
    def native_value(self) -> int:
        return self.tracker.doubles_today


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


class LastReasonSensor(_CoffeeSensor):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:information-outline"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_reason", "Last reason")

    @property
    def native_value(self) -> str | None:
        result = self.tracker.last_result
        return result.reason if result else None
