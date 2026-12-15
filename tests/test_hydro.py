import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from aquasolar.agent import synthetic_weather
from aquasolar.chat import ChatService, TOOLS
from aquasolar.science import hydro_hybrid


class HydroHybridMath(unittest.TestCase):
    """Hand-checkable cases for the shared grid connection."""

    def setUp(self):
        # Two identical days: 1 MWp gives 0.5 MW for 4 midday hours, zero otherwise.
        day = np.zeros(24); day[10:14] = 0.5
        self.profile = np.concatenate([day, day])

    def test_pv_below_connection_is_never_curtailed_with_flexible_hydro(self):
        r = hydro_hybrid(self.profile, hydro_mw=10, hydro_capacity_factor=0.5, pv_sizes_mw=[10], water_limit_mw=None)
        s = r["scenarios"][0]
        self.assertAlmostEqual(s["pv_energy_mwh"], 40.0)           # 10 MW x 0.5 x 4 h x 2 days
        self.assertEqual(s["flexible"]["pv_curtailed_fraction"], 0.0)
        self.assertAlmostEqual(s["flexible"]["hydro_delivered_mwh"], 240.0)  # 0.5 x 10 MW x 48 h fits in the room left
        self.assertAlmostEqual(s["flexible"]["hydro_water_held_back_fraction"], 0.0)

    def test_must_run_hydro_curtails_pv_above_remaining_room(self):
        # Hydro flat at 0.8 x 10 = 8 MW leaves 2 MW; PV of 20 MW makes 10 MW at midday -> 8 of 10 MW lost.
        r = hydro_hybrid(self.profile, 10, 0.8, [20], None)
        s = r["scenarios"][0]
        self.assertAlmostEqual(s["must_run"]["pv_curtailed_fraction"], 0.8)
        self.assertAlmostEqual(s["flexible"]["pv_curtailed_fraction"], 0.0)  # 10 MW PV peak = C exactly

    def test_pv_above_connection_is_clipped_even_when_hydro_is_flexible(self):
        r = hydro_hybrid(self.profile, 10, 0.1, [40], None)  # 20 MW midday PV through a 10 MW connection
        self.assertAlmostEqual(r["scenarios"][0]["flexible"]["pv_curtailed_fraction"], 0.5)

    def test_water_and_grid_limits(self):
        r = hydro_hybrid(self.profile, 10, 0.4, [5, 15], water_limit_mw=12)
        self.assertEqual(r["grid_limited_pv_mw"], 10)
        self.assertEqual([s["exceeds_water_limit"] for s in r["scenarios"]], [False, True])
        r = hydro_hybrid(self.profile, 10, 0.4, [5], water_limit_mw=3)
        self.assertEqual(r["grid_limited_pv_mw"], 3)

    def test_energy_is_conserved_and_never_exceeds_connection(self):
        rng = np.random.default_rng(1)
        profile = rng.uniform(0, 0.8, 24 * 30)
        r = hydro_hybrid(profile, 50, 0.6, [25, 50, 75], None)
        for s in r["scenarios"]:
            self.assertLessEqual(s["connection_energy_mwh_flexible"], 50 * 24 * 30 + 1e-6)
            self.assertLessEqual(s["flexible"]["pv_curtailed_fraction"], s["must_run"]["pv_curtailed_fraction"] + 1e-12)

    def test_invalid_inputs_rejected(self):
        for args in [(self.profile[:-1], 10, 0.4, [5], None), (self.profile, 0, 0.4, [5], None),
                     (self.profile, 10, 1.5, [5], None), (-self.profile, 10, 0.4, [5], None)]:
            with self.assertRaises(ValueError):
                hydro_hybrid(*args)


class HydroTool(unittest.TestCase):
    def test_tool_registered_and_runs_with_offline_weather(self):
        self.assertIn('assess_hydro_hybrid', [t['function']['name'] for t in TOOLS])
        with tempfile.TemporaryDirectory() as tmp:
            c = ChatService(Path(tmp), lambda _: {})
            weather = synthetic_weather(15.2, 105.4, 2023)
            source = {"name": "Synthetic test weather", "url": None}
            with patch.object(c.client, 'weather', return_value=(weather, source)):
                out = c.execute('assess_hydro_hybrid', {'plant_name': 'Test dam', 'lat': 15.2, 'lon': 105.4,
                                'hydro_mw': 36, 'pv_mw': 45, 'reservoir_area_km2': 288},
                                lambda *a: None, lambda: None, {'artifacts': []})
            self.assertEqual([s['pv_to_connection'] for s in out['scenarios']], [0.5, 1.0, 1.5, 1.25])
            self.assertAlmostEqual(out['water_limit_mw'], 2880.0)
            self.assertEqual(out['grid_limited_pv_mw'], 36)
            saved = json.loads((Path(tmp) / 'hydro-runs' / (out['hydro_run_id'] + '.json')).read_text(encoding='utf-8'))
            self.assertEqual(saved['plant'], 'Test dam')
            for s in out['scenarios']:
                self.assertLessEqual(s['curtailed_pct_flexible_hydro'], s['curtailed_pct_must_run_hydro'])

    def test_missing_capacity_is_an_error_not_a_guess(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = ChatService(Path(tmp), lambda _: {})
            with self.assertRaises(KeyError):
                c.execute('assess_hydro_hybrid', {'lat': 15.2, 'lon': 105.4}, lambda *a: None, lambda: None, {'artifacts': []})


if __name__ == '__main__':
    unittest.main()
