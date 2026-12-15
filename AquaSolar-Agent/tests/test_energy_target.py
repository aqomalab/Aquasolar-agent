import unittest

from aquasolar.workflow import PLANNING_YIELD, parse_task, parse_targets


class EnergyTargetTests(unittest.TestCase):
    def test_chinese_wan_kwh(self):
        p = parse_task({'prompt': '帮我在河北石家庄附近找一个年发电量为3000万千瓦时发电量的湖泊', 'country': 'China'})
        self.assertEqual(p['mode'], 'B')
        self.assertEqual(p['target_energy_mwh'], 30000)
        self.assertAlmostEqual(p['target_mwp'], 30000 / PLANNING_YIELD, places=3)
        self.assertTrue(p['target_understood'])

    def test_kwh_is_not_read_as_kw(self):
        mwp, mwh = parse_targets('年发电3000 kWh')
        self.assertEqual(mwh, 3)
        self.assertAlmostEqual(mwp, 3 / PLANNING_YIELD, places=3)

    def test_units(self):
        self.assertEqual(parse_targets('30,000 MWh per year')[1], 30000)
        self.assertEqual(parse_targets('5 GWh')[1], 5000)
        self.assertEqual(parse_targets('每年1亿度电')[1], 100000)
        self.assertEqual(parse_targets('3000万度')[1], 30000)

    def test_capacity_still_works(self):
        self.assertEqual(parse_targets('10MWp'), (10, None))
        self.assertEqual(parse_targets('5000 kWp'), (5, None))
        self.assertEqual(parse_targets('3万千瓦'), (30, None))

    def test_bare_degree_is_ignored(self):
        self.assertEqual(parse_targets('温度30度'), (None, None))

    def test_conflicts_rejected(self):
        with self.assertRaises(ValueError):
            parse_targets('5 MWp and 3000 MWh')
        with self.assertRaises(ValueError):
            parse_targets('3000 MWh or 5000 MWh')

    def test_nearby_suffix_removed(self):
        p = parse_task({'prompt': '帮我在河北石家庄附近找一个年发电量为3000万千瓦时发电量的湖泊', 'country': 'China'})
        self.assertEqual(p['region'], '河北石家庄')

    def test_no_target_means_mode_a(self):
        p = parse_task({'prompt': '找合肥的水体'})
        self.assertEqual(p['mode'], 'A')
        self.assertFalse(p['target_understood'])


if __name__ == '__main__':
    unittest.main()
