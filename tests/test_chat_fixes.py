import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import aquasolar.agent as A
import aquasolar.chat as C
from aquasolar.chat import ChatService, resolve_target
from aquasolar.workflow import PLANNING_YIELD
from tests.test_multipolygon import RELATION, FakeClient


class WeatherClient(FakeClient):
    def weather(self, lat, lon, year, params, log):
        return A.synthetic_weather(lat, lon, year), {'name': 'synthetic test weather'}

    def literature(self, query):
        return [], {'name': 'none'}


def service(center_lon):
    root = Path(tempfile.mkdtemp())
    svc = ChatService(root, model=None)
    svc.client = WeatherClient([RELATION])
    place = [{'name': 'Test place', 'lat': 38.01, 'lon': center_lon, 'bbox': [0, 0, 0, 0]}]
    return svc, mock.patch.object(C, 'locate', lambda plan, client: place), mock.patch.object(A, 'PublicClient', lambda cache: svc.client)


class ChatFixTests(unittest.TestCase):
    def run_tools(self, center_lon, target):
        svc, p1, p2 = service(center_lon)
        with p1, p2:
            ev, chk, s = (lambda *a, **k: None), (lambda: None), {'artifacts': []}
            found = svc.execute('search_waters', {'region': 'x', 'country': 'China', 'target': target}, ev, chk, s)
            out = svc.execute('assess_water', {'search_id': found['search_id'], 'site_id': found['candidates'][0]['id'], 'target': target}, ev, chk, s)
        return found, out

    def test_reservoir_crossing_search_box_gets_energy(self):
        # The chat search box (centred at 114.07) cuts through the test reservoir (114.00-114.02).
        found, out = self.run_tools(114.07, '1 MWp')
        row = out['conclusions'][0]
        self.assertEqual(row['outcome'], 'Further investigation only; suitability is unverified')
        self.assertGreater(row['annual_mwh'], 0)

    def test_energy_target_converted_in_code(self):
        found, out = self.run_tools(114.01, '1000 MWh')
        self.assertEqual(found['target']['target_energy_mwh'], 1000)
        self.assertAlmostEqual(found['target']['target_mwp'], 1000 / PLANNING_YIELD, places=3)
        self.assertAlmostEqual(out['conclusions'][0]['modeled_project_mwp'], 1000 / PLANNING_YIELD, places=3)

    def test_resolve_target(self):
        self.assertEqual(resolve_target({'target': '5 MWp'})['target_mwp'], 5)
        self.assertEqual(resolve_target({'target': '3000万千瓦时'})['target_energy_mwh'], 30000)
        self.assertEqual(resolve_target({'target_mwp': 2})['target_mwp'], 2)  # older calls still work
        with self.assertRaises(ValueError):
            resolve_target({'target': 'big'})

    def test_regional_screening_shows_no_target(self):
        root = Path(tempfile.mkdtemp())
        run = root / 'runs' / ('a' * 32)
        run.mkdir(parents=True)
        (run / 'result.json').write_text(json.dumps({'id': 'a' * 32, 'created_at': 'x', 'config': {'region': 'R', 'source': 'live', 'mode': 'A', 'target_mwp': 5, 'prompt': ''}}))
        bad = root / 'runs' / ('b' * 32)
        bad.mkdir()
        (bad / 'result.json').write_text('{damaged')
        rows = ChatService(root, model=None).execute('list_assessments', {}, None, None, {})['assessments']
        self.assertEqual(len(rows), 1)  # the damaged file is skipped
        self.assertIsNone(rows[0]['target_mwp'])

    def test_damaged_chat_file_skipped(self):
        root = Path(tempfile.mkdtemp())
        (root / 'chats').mkdir()
        (root / 'chats' / ('c' * 32 + '.json')).write_text('{"title": "ok"}')
        (root / 'chats' / ('d' * 32 + '.json')).write_text('{damaged')
        self.assertEqual([r['title'] for r in ChatService(root, model=None).sessions()], ['ok'])


if __name__ == '__main__':
    unittest.main()
