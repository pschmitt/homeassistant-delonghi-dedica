"""Tests for De'Longhi Dedica profile classification (power-shape + context)."""

from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "custom_components.delonghi_dedica"
PACKAGE_PATH = ROOT / "custom_components" / "delonghi_dedica"

package = types.ModuleType(PACKAGE)
package.__path__ = [str(PACKAGE_PATH)]
sys.modules.setdefault(PACKAGE, package)


def _load_module(name: str) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(
        f"{PACKAGE}.{name}",
        PACKAGE_PATH / f"{name}.py",
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


Thresholds = _load_module("models").Thresholds
classify_cycle = _load_module("profile").classify_cycle


THRESHOLDS = Thresholds(
    start_threshold_w=300.0,
    idle_threshold_w=25.0,
    start_confirm_seconds=3.0,
    idle_confirm_seconds=6.0,
    cooldown_seconds=20.0,
    min_duration_seconds=10.0,
    max_duration_seconds=180.0,
    min_energy_wh=0.8,
    max_energy_wh=30.0,
    signature_min_w=30.0,
    signature_max_w=300.0,
    signature_confirm_seconds=2.0,
    min_signature_seconds=10.0,
    max_signature_start_seconds=60.0,
    flush_max_power_w=400.0,
    high_power_w=1000.0,
    transition_high_w=800.0,
    low_power_w=100.0,
    sustained_heat_run_seconds=6.0,
    brew_min_transitions=4,
    brew_min_peak_w=800.0,
    warm_window_seconds=900.0,
    pump_floor_min_w=10.0,
    pump_floor_max_w=150.0,
    brew_min_pump_seconds=2.0,
    brew_min_pump_chops=2,
)

WARM = 60.0  # idle seconds before the cycle: machine recently used
COLD = 7200.0  # long idle: machine cold


class TestProfileClassification(unittest.TestCase):
    """Classifier behavior, with feature values drawn from real labeled traces."""

    # --- warm machine: any heater-engaged, bounded cycle is a brew ---

    def test_warm_double_plateau_is_brew(self) -> None:
        # Dedica double: ~22 s solid plateau, few transitions.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=28.0,
                energy_wh=8.5,
                max_power_w=1389.0,
                transitions=2,
                max_high_run_s=22.0,
                idle_before_s=WARM,
            ),
            ("brew", "warm_brew"),
        )

    def test_warm_single_short_run_is_brew(self) -> None:
        # Real single that used to fall through: 4 s plateau, only 3 transitions.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=17.0,
                energy_wh=2.9,
                max_power_w=1366.0,
                transitions=3,
                max_high_run_s=4.0,
                idle_before_s=WARM,
            ),
            ("brew", "warm_brew"),
        )

    def test_warm_short_single_is_brew(self) -> None:
        # Real short single (13.7 s) that used to be ignored as too_short.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=13.7,
                energy_wh=0.95,
                max_power_w=1369.0,
                transitions=3,
                max_high_run_s=2.0,
                idle_before_s=WARM,
            ),
            ("brew", "warm_brew"),
        )

    def test_warm_long_plateau_is_steam(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=200.0,
                energy_wh=20.0,
                max_power_w=1380.0,
                transitions=1,
                max_high_run_s=40.0,
                idle_before_s=WARM,
            ),
            ("steam", "plateau_too_long"),
        )

    def test_warm_too_short_is_ignored(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=8.0,
                energy_wh=1.0,
                max_power_w=1300.0,
                transitions=2,
                max_high_run_s=2.0,
                idle_before_s=WARM,
            ),
            ("ignored", "too_short"),
        )

    def test_warm_brew_too_much_energy_is_steam(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=120.0,
                energy_wh=35.0,
                max_power_w=1400.0,
                transitions=10,
                max_high_run_s=3.0,
                idle_before_s=WARM,
            ),
            ("steam", "energy_too_high"),
        )

    # --- cold machine: sustained plateau = heating up, choppy = brew ---

    def test_cold_plateau_is_heating_up(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=16.0,
                energy_wh=5.5,
                max_power_w=1374.0,
                transitions=1,
                max_high_run_s=12.0,
                idle_before_s=COLD,
            ),
            ("heating_up", "sustained_heating"),
        )

    def test_cold_heatup_with_maintenance_tail(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=31.0,
                energy_wh=7.34,
                max_power_w=1361.0,
                transitions=4,
                max_high_run_s=15.0,
                idle_before_s=COLD,
            ),
            ("heating_up", "sustained_heating"),
        )

    def test_cold_choppy_brew_matches(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=24.0,
                energy_wh=3.4,
                max_power_w=1411.0,
                transitions=9,
                max_high_run_s=2.0,
                idle_before_s=COLD,
            ),
            ("brew", "matched_profile"),
        )

    # --- flush / hot water ---

    def test_flush_no_pump_data_is_legacy_steam(self) -> None:
        # No pump signal available (pump_run_s omitted): can't tell -> legacy label.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=16.0,
                energy_wh=0.16,
                max_power_w=52.0,
                transitions=0,
                max_high_run_s=0.0,
                idle_before_s=WARM,
            ),
            ("steam", "no_heater"),
        )

    def test_flush_is_pump_only_low_power(self) -> None:
        # Real flush: heater never engages (~50 W), pump pushes water through.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=16.0,
                energy_wh=0.16,
                max_power_w=52.0,
                transitions=0,
                max_high_run_s=0.0,
                idle_before_s=WARM,
                pump_run_s=14.0,
            ),
            ("flush", "pump_only"),
        )

    def test_low_power_no_pump_is_ignored(self) -> None:
        # Low-power blip with no pump (e.g. a keep-warm pulse that started a
        # candidate) -> ignored, not a flush.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=6.0,
                energy_wh=0.4,
                max_power_w=290.0,
                transitions=0,
                max_high_run_s=0.0,
                idle_before_s=WARM,
                pump_run_s=0.0,
            ),
            ("ignored", "no_heater_no_pump"),
        )

    # --- pump-floor signal (coherent 2PM feed): pump ran => brew; none => steam ---

    def test_pump_run_makes_a_brew(self) -> None:
        # Double brew: heater + ~8 s of ~42 W pump floor in the heater-off gaps.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=28.0,
                energy_wh=8.5,
                max_power_w=1389.0,
                transitions=2,
                max_high_run_s=22.0,
                idle_before_s=WARM,
                pump_run_s=8.0,
            ),
            ("brew", "pump_detected"),
        )

    def test_saturated_double_with_minimal_pump_is_brew(self) -> None:
        # Real case 2026-06-20 16:14: a double saturated the thermoblock (heater
        # nearly continuous), so at 1 Hz only ~1 s of pump floor was caught — below
        # brew_min_pump_seconds. But it showed 2 mid-cycle chops -> rescued to brew.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=19.0,
                energy_wh=3.17,
                max_power_w=1249.0,
                transitions=3,
                max_high_run_s=8.0,
                idle_before_s=WARM,
                pump_run_s=1.0,
                pump_chops=2,
            ),
            ("brew", "pump_chopped"),
        )

    def test_cold_heatup_ramp_transient_is_not_a_brew(self) -> None:
        # Real risk (2PM-coherent heat-up, 2026-06-20): a heater on/off ramp parked
        # ONE sample in the pump band -> pump_run_s ~1 s AND 1 chop. With the strict
        # 2 s / 2 chop thresholds this is not a brew; being cold + a sustained
        # plateau, it is classified heating_up (not false-counted as coffee).
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=26.0,
                energy_wh=6.0,
                max_power_w=1231.0,
                transitions=4,
                max_high_run_s=12.0,
                idle_before_s=COLD,
                pump_run_s=1.0,
                pump_chops=1,
            ),
            ("heating_up", "sustained_heating"),
        )

    def test_warm_steam_without_pump_is_steam(self) -> None:
        # The old caveat: warm steam looked like a warm brew. The pump never ran
        # (heater-only, gaps at true zero) -> correctly steam now.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=60.0,
                energy_wh=20.0,
                max_power_w=1389.0,
                transitions=2,
                max_high_run_s=16.0,
                idle_before_s=WARM,
                pump_run_s=0.0,
            ),
            ("steam", "no_pump"),
        )

    def test_cold_heatup_without_pump_is_heating_up(self) -> None:
        # Cold warm-up: heater plateau, no pump -> its own heating_up state.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=16.0,
                energy_wh=5.5,
                max_power_w=1374.0,
                transitions=1,
                max_high_run_s=12.0,
                idle_before_s=COLD,
                pump_run_s=0.0,
            ),
            ("heating_up", "sustained_heating"),
        )

    def test_cold_choppy_no_pump_is_heating_up(self) -> None:
        # Real turn-on heat-up (2026-06-20): a cold thermoblock's bang-bang heater
        # is choppy (short max_high_run), not a smooth plateau, and runs no pump.
        # Still a warm-up, not steam — cold + no pump => heating_up.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=16.0,
                energy_wh=2.0,
                max_power_w=1300.0,
                transitions=9,
                max_high_run_s=4.0,
                idle_before_s=COLD,
                pump_run_s=0.0,
            ),
            ("heating_up", "cold_no_pump"),
        )

    def test_pump_but_too_long_is_hot_water(self) -> None:
        # Long water dispense: pump ran but beyond brew bounds.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=200.0,
                energy_wh=12.0,
                max_power_w=1380.0,
                transitions=4,
                max_high_run_s=3.0,
                idle_before_s=WARM,
                pump_run_s=30.0,
            ),
            ("steam", "long_dispense"),
        )

    def test_pump_but_too_short_is_ignored(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=6.0,
                energy_wh=0.5,
                max_power_w=1300.0,
                transitions=2,
                max_high_run_s=1.0,
                idle_before_s=WARM,
                pump_run_s=3.0,
            ),
            ("ignored", "too_short"),
        )

    def test_saturated_double_rescued_by_pump_chops(self) -> None:
        # Real case 2026-06-20 16:23: a double saturated the thermoblock so hard
        # (already hot from the prior double ~50 s earlier) that at 1 Hz the pump
        # floor rounded *below* brew_min_pump_seconds (~0.9 s). But it showed 2
        # genuine pump chops (high -> ~42 W -> high) mid-cycle -> still a brew.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=22.0,
                energy_wh=5.0,
                max_power_w=1280.0,
                transitions=3,
                max_high_run_s=13.0,
                idle_before_s=WARM,
                pump_run_s=0.9,
                pump_chops=2,
            ),
            ("brew", "pump_chopped"),
        )

    def test_steam_end_ramp_blip_is_not_a_chop(self) -> None:
        # Steam: heater-only plateau whose only in-band sample is the closing ramp
        # to zero (high -> ~40 W -> zero, never back to high). That is NOT a chop,
        # so even a sub-threshold pump_run_s must stay steam, not flip to brew.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=60.0,
                energy_wh=20.0,
                max_power_w=1389.0,
                transitions=2,
                max_high_run_s=16.0,
                idle_before_s=WARM,
                pump_run_s=0.8,
                pump_chops=0,
            ),
            ("steam", "no_pump"),
        )

    def test_pump_seconds_still_win_without_chops(self) -> None:
        # Clear brew: plenty of pump seconds, chops not needed -> pump_detected.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=28.0,
                energy_wh=8.5,
                max_power_w=1389.0,
                transitions=2,
                max_high_run_s=22.0,
                idle_before_s=WARM,
                pump_run_s=8.0,
                pump_chops=0,
            ),
            ("brew", "pump_detected"),
        )

    def test_flush_gate_wins_before_pump_brew_logic(self) -> None:
        # A flush is pump-only (no heater) -> the low-power flush gate wins before
        # the brew pump logic, so lots of pump seconds still reads flush, not brew.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=16.0,
                energy_wh=0.16,
                max_power_w=52.0,
                transitions=0,
                max_high_run_s=0.0,
                idle_before_s=WARM,
                pump_run_s=12.0,
            ),
            ("flush", "pump_only"),
        )


if __name__ == "__main__":
    unittest.main()
