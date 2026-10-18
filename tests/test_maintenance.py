"""Maintenance learning must never invent an interval before an LED report."""

import importlib.util
import sys
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "dedica_maintenance",
    Path(__file__).resolve().parents[1] / "custom_components/delonghi_dedica/maintenance.py",
)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
DescalingHistory = module.DescalingHistory


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 10, 18, tzinfo=UTC)
        self.history = DescalingHistory(water_source="tap")
        self.history.mark_descaled(self.start)

    def test_no_factory_threshold_invented(self):
        self.history.brews = 1000
        self.history.water_ml = 100000
        self.assertIsNone(self.history.brews_remaining)
        self.assertIsNone(self.history.expected_warning_at(self.start + timedelta(days=100)))

    def test_warning_learns_once_and_completion_preserves_learning(self):
        h = self.history
        h.brews, h.water_ml = 200, 12000
        h.mark_warning(self.start + timedelta(days=100))
        h.mark_warning(self.start + timedelta(days=101))
        self.assertEqual(len(h.observations), 1)
        self.assertEqual(h.brews_remaining, 0)
        h.mark_descaled(self.start + timedelta(days=102))
        self.assertEqual(h.brews_remaining, 200)
        self.assertEqual(h.water_ml, 0)
        self.assertEqual(len(h.observations), 1)
        h.brews, h.water_ml = 20, 1200
        self.assertEqual(h.brews_remaining, 180)
        self.assertIsNone(h.expected_warning_at(self.start + timedelta(days=103)))
        self.assertEqual(
            h.expected_warning_at(self.start + timedelta(days=112)),
            self.start + timedelta(days=202),
        )

    def test_water_conditions_must_match(self):
        h = self.history
        h.brews, h.water_ml = 200, 12000
        h.mark_warning(self.start + timedelta(days=100))
        h.mark_descaled(self.start + timedelta(days=101))
        h.hardness_setting = "soft"
        self.assertIsNone(h.brews_remaining)

    def test_history_round_trip_and_bounds(self):
        h = self.history
        for i in range(15):
            h.mark_descaled(self.start + timedelta(days=i * 100))
            h.brews, h.water_ml = 200, 12000
            h.mark_warning(self.start + timedelta(days=i * 100 + 99))
        restored = DescalingHistory.restore(h.snapshot())
        self.assertEqual(restored.snapshot(), h.snapshot())
        self.assertEqual(len(restored.observations), 12)
        restored.mark_descaled(self.start + timedelta(days=1500))
        restored.brews = 300
        self.assertEqual(restored.brews_remaining, 0)

    def test_empty_interval_not_learned(self):
        self.history.mark_warning(self.start + timedelta(days=10))
        self.assertEqual(self.history.observations, [])
