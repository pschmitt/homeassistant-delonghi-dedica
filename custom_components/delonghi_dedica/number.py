"""Numbers for De'Longhi Dedica (runtime water-estimate calibration)."""

from __future__ import annotations

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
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
    async_add_entities([BrewWaterRateNumber(tracker), LowWaterThresholdNumber(tracker)])


class _TrackerNumber(CoffeeCycleEntity, RestoreNumber):
    """A tracker attribute exposed as a restored, user-adjustable number.

    The parameters.yaml value is only the default; once set here the value
    survives restarts. Changes apply to cycles completed afterwards.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attribute: str

    def __init__(self, tracker: CoffeeCycleTracker, key: str, name: str) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_translation_key = key

    async def async_added_to_hass(self) -> None:
        last = await self.async_get_last_number_data()
        if last is not None and last.native_value is not None:
            setattr(self.tracker, self._attribute, float(last.native_value))
        await super().async_added_to_hass()

    @property
    def native_value(self) -> float:
        return getattr(self.tracker, self._attribute)

    async def async_set_native_value(self, value: float) -> None:
        setattr(self.tracker, self._attribute, float(value))
        self.tracker._async_notify()


class BrewWaterRateNumber(_TrackerNumber):
    """mL dispensed per second of brew; scale it by actual / estimated tank use."""

    _attribute = "brew_water_ml_per_second"
    _attr_icon = "mdi:water-pump"
    _attr_native_unit_of_measurement = "mL/s"
    _attr_native_min_value = 0.5
    _attr_native_max_value = 5.0
    _attr_native_step = 0.01

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "brew_water_rate", "Brew water rate")


class LowWaterThresholdNumber(_TrackerNumber):
    """Estimated tank level at which "Water low" turns on."""

    _attribute = "low_water_threshold_ml"
    _attr_icon = "mdi:water-alert"
    _attr_native_unit_of_measurement = "mL"
    _attr_native_min_value = 0
    _attr_native_max_value = 1000
    _attr_native_step = 10

    def __init__(self, tracker: CoffeeCycleTracker) -> None:
        super().__init__(tracker, "low_water_threshold", "Low water threshold")
