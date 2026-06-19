"""Sensors for Coffee Cycle."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy, UnitOfTime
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
            CoffeesTodaySensor(tracker),
            TotalBrewsSensor(tracker),
        ]
    )


class _CoffeeSensor(CoffeeCycleEntity, SensorEntity):
    def __init__(self, tracker: CoffeeCycleTracker, key: str) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_{key}"


class StateSensor(_CoffeeSensor):
    _attr_translation_key = "state"
    _attr_icon = "mdi:coffee-maker-check"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "state")

    @property
    def native_value(self) -> str:
        if self.tracker.active:
            return "brewing"
        if self.tracker.in_cooldown:
            return "cooldown"
        return "idle"


class LastClassificationSensor(_CoffeeSensor):
    _attr_translation_key = "last_classification"
    _attr_icon = "mdi:tag-outline"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_classification")

    @property
    def native_value(self) -> str | None:
        return self.tracker.last_result.classification if self.tracker.last_result else None

    @property
    def extra_state_attributes(self) -> dict:
        result = self.tracker.last_result
        if result is None:
            return {}
        return {"reason": result.reason, "signature_seen": result.signature_seen}


class LastDurationSensor(_CoffeeSensor):
    _attr_translation_key = "last_duration"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:timer-outline"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_duration")

    @property
    def native_value(self) -> float | None:
        return round(self.tracker.last_result.duration_s, 1) if self.tracker.last_result else None


class LastEnergySensor(_CoffeeSensor):
    _attr_translation_key = "last_energy"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.WATT_HOUR
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:lightning-bolt-outline"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "last_energy")

    @property
    def native_value(self) -> float | None:
        result = self.tracker.last_result
        return round(result.energy_wh, 3) if result and result.energy_wh is not None else None


class CoffeesTodaySensor(_CoffeeSensor):
    _attr_translation_key = "coffees_today"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:coffee-to-go"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "coffees_today")

    @property
    def native_value(self) -> int:
        return self.tracker.today_count


class TotalBrewsSensor(_CoffeeSensor):
    _attr_translation_key = "total_brews"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:counter"

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "total_brews")

    @property
    def native_value(self) -> int:
        return self.tracker.total_brews
