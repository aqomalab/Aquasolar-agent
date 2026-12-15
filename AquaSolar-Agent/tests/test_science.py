"""Numerical invariants and failure cases; synthetic fixtures are not field validation."""
import unittest
import numpy as np
import pandas as pd
from shapely.geometry import box, mapping, Polygon
from aquasolar.science import area_m2, capacity, economics, hydro_delivery, summarize_power, simulate_pv
from aquasolar.agent import BASELINE, synthetic_weather


class ScienceTests(unittest.TestCase):
    def test_geodesic_equatorial_square(self):
        area = area_m2(mapping(box(0, 0, 1, 1)))
        self.assertAlmostEqual(area / 1e6, 12308.778361, places=3)

    def test_hole_deducted(self):
        outer, inner = box(0, 0, 1, 1), box(.2,.2,.4,.4)
        polygon = Polygon(outer.exterior.coords, [inner.exterior.coords])
        self.assertAlmostEqual(area_m2(mapping(polygon)), area_m2(mapping(outer))-area_m2(mapping(inner)), places=2)

    def test_invalid_geometry_rejected(self):
        with self.assertRaises(ValueError):
            area_m2({"type":"Polygon","coordinates":[[[0,0],[1,1],[0,1],[1,0],[0,0]]]})

    def test_capacity_unit_conversion(self):
        self.assertEqual(capacity(1_000_000, .1, 100), 10)
        self.assertEqual(capacity(0, .1, 100), 0)

    def test_invalid_parameters(self):
        for coverage in (-.1, 1.1, float("nan"), True):
            with self.assertRaises(ValueError):
                capacity(1000, coverage, 100)

    def test_leap_year_energy(self):
        index = pd.date_range("2020-01-01", "2021-01-01", freq="h", inclusive="left", tz="UTC")
        result = summarize_power(pd.Series(1.0,index=index),1,2020)
        self.assertEqual(result["hours"],8784)
        self.assertEqual(result["annual_mwh"],8.784)
        self.assertAlmostEqual(sum(result["monthly_mwh"]),8.784)

    def test_gap_is_not_imputed(self):
        index = pd.date_range("2023-01-01", "2024-01-01", freq="h", inclusive="left", tz="UTC")
        with self.assertRaises(ValueError):
            summarize_power(pd.Series(1,index=index).drop(index[10]),1,2023)

    def test_duplicate_timestamps_rejected(self):
        index = pd.date_range("2023-01-01", periods=8760, freq="h", tz="UTC").tolist()
        index[3]=index[2]
        with self.assertRaises(ValueError):
            summarize_power(pd.Series(1,index=index),1,2023)

    def test_pv_nonnegative_and_clipped(self):
        weather=synthetic_weather(3,101,2023)
        result,power=simulate_pv(weather,3,101,1,BASELINE,2023)
        self.assertTrue(np.isfinite(power).all())
        self.assertGreater(result["annual_mwh"],0)
        self.assertLessEqual(power.max(),1000/BASELINE["dc_ac"]+1e-8)
        self.assertAlmostEqual(result["annual_mwh"],sum(result["monthly_mwh"]),places=8)

    def test_zero_irradiance(self):
        weather=synthetic_weather(3,101,2023)
        weather["ghi"]=0
        result,_=simulate_pv(weather,3,101,1,BASELINE,2023)
        self.assertEqual(result["annual_mwh"],0)

    def test_weather_missing_rejected(self):
        weather=synthetic_weather(3,101,2023)
        weather.iloc[10,0]=np.nan
        with self.assertRaises(ValueError):
            simulate_pv(weather,3,101,1,BASELINE,2023)

    def test_hydro_energy_balance(self):
        r=hydro_delivery([5,9],[4,4],10)
        self.assertEqual(r["solar_delivered_mwh"],5)
        self.assertEqual(r["curtailed_mwh"],3)

    def test_hydro_over_grid_rejected(self):
        with self.assertRaises(ValueError):
            hydro_delivery([11],[1],10)

    def test_zero_solar_curtailment_fraction(self):
        self.assertIsNone(hydro_delivery([1],[0],2)["curtailment_fraction"])

    def test_economic_analytic_case(self):
        p={"capex_kw":1000,"opex_kw":0,"tariff":1,"discount":0,"degradation":0,"years":2,"currency":"MYR"}
        r=economics(1,1000,p)
        self.assertEqual(r["npv"],1_000_000)
        self.assertEqual(r["lcoe"],.5)
        self.assertEqual(r["simple_payback_year"],1)

    def test_zero_energy_not_lcoe(self):
        p={"capex_kw":1000,"opex_kw":0,"tariff":1,"discount":0,"degradation":0,"years":2,"currency":"MYR"}
        with self.assertRaises(ValueError):
            economics(1,0,p)


if __name__ == "__main__":
    unittest.main()
