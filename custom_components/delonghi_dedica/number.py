"""Numbers for De'Longhi Dedica (runtime water and bean estimate calibration)."""

from __future__ import annotations

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import CoffeeCycleEntity, GrinderEntity
from .grinder import GrinderTracker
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
            BrewWaterRateNumber(tracker),
            LowWaterThresholdNumber(tracker),
            GrindRateNumber(grinder),
            HopperCapacityNumber(grinder),
            LowBeansThresholdNumber(grinder),
        ]
    )


class _AttributeNumber:
    """A tracker attribute exposed as a restored, user-adjustable number.

    The parameters.yaml value is only the default; once set here the value
    survives restarts. Changes apply to cycles completed afterwards.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attribute: str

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


class _TrackerNumber(_AttributeNumber, CoffeeCycleEntity, RestoreNumber):
    def __init__(self, tracker: CoffeeCycleTracker, key: str, name: str) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_translation_key = key


class _GrinderNumber(_AttributeNumber, GrinderEntity, RestoreNumber):
    def __init__(self, tracker: GrinderTracker, key: str, name: str) -> None:
        super().__init__(tracker)
        self._attr_unique_id = f"{tracker.config_entry.entry_id}_grinder_{key}"
        self._attr_name = name
        self._attr_translation_key = f"grinder_{key}"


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


class GrindRateNumber(_GrinderNumber):
    """Grams of beans ground per second; scale it by actual / estimated hopper use."""

    _attribute = "grind_beans_g_per_second"
    _attr_icon = "mdi:speedometer"
    _attr_native_unit_of_measurement = "g/s"
    _attr_native_min_value = 0.1
    _attr_native_max_value = 5.0
    _attr_native_step = 0.01

    def __init__(self, tracker: GrinderTracker) -> None:
        super().__init__(tracker, "grind_rate", "Grind rate")


class HopperCapacityNumber(_GrinderNumber):
    """Beans in a full hopper, what "Beans refilled" resets to."""

    _attribute = "bean_hopper_capacity_g"
    _attr_icon = "mdi:seed-outline"
    _attr_native_unit_of_measurement = "g"
    _attr_native_min_value = 50
    _attr_native_max_value = 2000
    _attr_native_step = 10

    def __init__(self, tracker: GrinderTracker) -> None:
        super().__init__(tracker, "hopper_capacity", "Bean hopper capacity")


class LowBeansThresholdNumber(_GrinderNumber):
    """Estimated hopper level at which "Beans low" turns on."""

    _attribute = "low_beans_threshold_g"
    _attr_icon = "mdi:seed-off-outline"
    _attr_native_unit_of_measurement = "g"
    _attr_native_min_value = 0
    _attr_native_max_value = 1000
    _attr_native_step = 5

    def __init__(self, tracker: GrinderTracker) -> None:
        super().__init__(tracker, "low_beans_threshold", "Low beans threshold")
