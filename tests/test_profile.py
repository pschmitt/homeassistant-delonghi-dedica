"""Tests for De'Longhi Dedica profile classification (power-shape + context)."""

from __future__ import annotations

import unittest
import importlib.util
import sys
import types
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
    start_threshold_w=150.0,
    idle_threshold_w=25.0,
    start_confirm_seconds=3.0,
    idle_confirm_seconds=6.0,
    cooldown_seconds=20.0,
    min_duration_seconds=15.0,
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
    double_shot_min_energy_wh=4.0,
)

WARM = 60.0     # idle seconds before the cycle: machine recently used
COLD = 7200.0   # long idle: machine cold


class TestProfileClassification(unittest.TestCase):
    """Classifier behavior, with feature values drawn from real labeled traces."""

    def test_brew_choppy_high_peak_matches(self) -> None:
        # Real single shot: peaks ~1410 W, many transitions, never sustains >1 kW.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS, duration_s=24.0, energy_wh=3.4, max_power_w=1411.0,
                transitions=9, max_high_run_s=2.0, idle_before_s=WARM,
            ),
            ("brew", "matched_profile"),
        )

    def test_low_energy_brew_still_counts(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS, duration_s=36.0, energy_wh=1.9, max_power_w=1407.0,
                transitions=8, max_high_run_s=2.0, idle_before_s=WARM,
            ),
            ("brew", "matched_profile"),
        )

    def test_flush_has_no_heater(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS, duration_s=16.0, energy_wh=0.16, max_power_w=52.0,
                transitions=0, max_high_run_s=0.0, idle_before_s=WARM,
            ),
            ("steam_or_hot_water", "no_heater"),
        )

    def test_cold_plateau_is_heatup(self) -> None:
        # Long >1 kW plateau on a COLD machine -> the warm-up.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS, duration_s=16.0, energy_wh=5.5, max_power_w=1374.0,
                transitions=1, max_high_run_s=12.0, idle_before_s=COLD,
            ),
            ("steam_or_hot_water", "sustained_heating"),
        )

    def test_cold_heatup_with_maintenance_tail(self) -> None:
        # Cold start: long plateau + a PID tail (~4 transitions). Cold -> heat-up.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS, duration_s=31.0, energy_wh=7.34, max_power_w=1361.0,
                transitions=4, max_high_run_s=15.0, idle_before_s=COLD,
            ),
            ("steam_or_hot_water", "sustained_heating"),
        )

    def test_warm_plateau_is_brew(self) -> None:
        # THE FIX: a Dedica double saturates the thermoblock -> ~22 s solid plateau,
        # only 2 transitions. On a WARM machine that's a brew, not a heat-up.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS, duration_s=28.0, energy_wh=8.5, max_power_w=1389.0,
                transitions=2, max_high_run_s=22.0, idle_before_s=WARM,
            ),
            ("brew", "warm_plateau"),
        )

    def test_warm_long_plateau_is_steam(self) -> None:
        # A very long warm plateau is steam/hot water, not a shot.
        self.assertEqual(
            classify_cycle(
                THRESHOLDS, duration_s=200.0, energy_wh=20.0, max_power_w=1380.0,
                transitions=1, max_high_run_s=40.0, idle_before_s=WARM,
            ),
            ("steam_or_hot_water", "plateau_too_long"),
        )

    def test_too_short_is_ignored(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS, duration_s=8.0, energy_wh=2.0, max_power_w=1300.0,
                transitions=6, max_high_run_s=2.0, idle_before_s=WARM,
            ),
            ("ignored", "too_short"),
        )

    def test_brew_shaped_but_too_much_energy(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS, duration_s=120.0, energy_wh=35.0, max_power_w=1400.0,
                transitions=10, max_high_run_s=3.0, idle_before_s=WARM,
            ),
            ("steam_or_hot_water", "energy_too_high"),
        )


if __name__ == "__main__":
    unittest.main()
