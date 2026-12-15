import unittest

from aquasolar.agent import economics_section
from aquasolar.science import economics

INPUTS = {'currency': 'MYR', 'capex_kw': 3000, 'opex_kw': 40, 'tariff': 0.35, 'discount': 0.08, 'years': 25, 'degradation': 0.005}
esc = lambda v: str(v)


class EconomicsReportTests(unittest.TestCase):
    def test_no_scenario(self):
        self.assertIn('No economic scenario', economics_section(None, [], esc))

    def test_profitable_table(self):
        site = {'name': 'Lake A', 'economics': economics(1.0, 1354.6, INPUTS)}
        text = economics_section(INPUTS, [site], esc)
        self.assertIn('| Lake A | 3,000,000 | 40,000 |', text)
        self.assertIn('8 years', text)
        self.assertIn('11 years', text)
        self.assertIn('Recovers costs', text)
        self.assertNotIn('"npv"', text)  # no raw JSON

    def test_loss_making_never_pays_back(self):
        bad = dict(INPUTS, capex_kw=20000)
        site = {'name': 'Lake B', 'economics': economics(1.0, 1354.6, bad)}
        text = economics_section(bad, [site], esc)
        self.assertIn('Not recovered within lifetime', text)
        self.assertIn('Does not recover costs', text)

    def test_sites_without_energy(self):
        self.assertIn('nothing was calculated', economics_section(INPUTS, [{'name': 'X', 'economics': None}], esc))


if __name__ == '__main__':
    unittest.main()
