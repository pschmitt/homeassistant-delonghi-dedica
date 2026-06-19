"""Tests for Coffee Cycle profile classification."""

from __future__ import annotations

import unittest
import importlib.util
import sys
import types
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "custom_components.coffee_cycle"
PACKAGE_PATH = ROOT / "custom_components" / "coffee_cycle"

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
    start_threshold_w=600.0,
    idle_threshold_w=25.0,
    start_confirm_seconds=3.0,
    idle_confirm_seconds=25.0,
    cooldown_seconds=45.0,
    min_duration_seconds=20.0,
    max_duration_seconds=180.0,
    min_energy_wh=3.0,
    max_energy_wh=30.0,
    signature_min_w=30.0,
    signature_max_w=300.0,
    signature_confirm_seconds=2.0,
    min_signature_seconds=10.0,
    max_signature_start_seconds=60.0,
)


class TestProfileClassification(unittest.TestCase):
    """Classifier behavior."""

    def test_matches_brew_profile(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=52.0,
                energy_wh=12.0,
                signature_seen=True,
                signature_seconds=21.0,
                signature_started_after_s=10.0,
            ),
            ("brew", "matched_profile"),
        )

    def test_rejects_missing_signature_as_steam_or_hot_water(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=40.0,
                energy_wh=8.0,
                signature_seen=False,
                signature_seconds=0.0,
                signature_started_after_s=None,
            ),
            ("steam_or_hot_water", "missing_brew_signature"),
        )

    def test_rejects_short_signature_as_steam_or_hot_water(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=59.0,
                energy_wh=8.0,
                signature_seen=True,
                signature_seconds=7.9,
                signature_started_after_s=44.0,
            ),
            ("steam_or_hot_water", "signature_too_short"),
        )

    def test_rejects_late_signature_as_steam_or_hot_water(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=88.0,
                energy_wh=20.0,
                signature_seen=True,
                signature_seconds=12.0,
                signature_started_after_s=61.0,
            ),
            ("steam_or_hot_water", "signature_too_late"),
        )

    def test_rejects_high_energy_as_steam_or_hot_water(self) -> None:
        self.assertEqual(
            classify_cycle(
                THRESHOLDS,
                duration_s=90.0,
                energy_wh=35.0,
                signature_seen=True,
                signature_seconds=20.0,
                signature_started_after_s=20.0,
            ),
            ("steam_or_hot_water", "energy_too_high"),
        )


if __name__ == "__main__":
    unittest.main()
