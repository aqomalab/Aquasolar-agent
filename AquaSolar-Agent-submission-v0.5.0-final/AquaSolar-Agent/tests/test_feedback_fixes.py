import ssl
import unittest
import urllib.error
from unittest import mock

import numpy as np
import pandas as pd

from aquasolar import providers
from aquasolar.providers import OVERPASS_SERVERS, PublicClient, protected_kind, tls_context
from aquasolar.science import ice_risk
from tests.test_multipolygon import RELATION, FakeClient, pts

# A nature reserve covering the whole test reservoir.
RESERVE = {'type': 'relation', 'id': 500, 'tags': {'leisure': 'nature_reserve', 'name': 'Test Reserve'},
           'members': [{'type': 'way', 'role': 'outer',
                        'geometry': pts((113.99, 37.99), (114.03, 37.99), (114.03, 38.03), (113.99, 38.03), (113.99, 37.99))}]}


class ProtectedClient(FakeClient):
    """Returns water for the water query and the reserve for the protected-area query."""

    def get(self, url, params, data=None, **kwargs):
        text = (data or b'').decode()
        elements = [RESERVE] if 'nature_reserve' in text else self.elements
        return {'elements': elements, 'osm3s': {}}, {'retrieved_at': 'test'}


class FeedbackFixTests(unittest.TestCase):
    def test_certifi_loaded(self):
        self.assertIsInstance(tls_context(), ssl.SSLContext)

    def test_mirror_used_when_main_server_busy(self):
        client = PublicClient(__import__('pathlib').Path(__import__('tempfile').mkdtemp()))
        calls = []

        def fake_get(url, params, data=None, attempts=4, cache_id=None):
            calls.append(url)
            if url == OVERPASS_SERVERS[0]:
                raise RuntimeError('Provider HTTP 502')
            return {'elements': []}, {'url': url}

        with mock.patch.object(client, 'get', fake_get):
            raw, source = client.overpass('[out:json];')
        self.assertEqual(calls, list(OVERPASS_SERVERS[:2]))  # stops at the first server that answers
        self.assertEqual(source['server'], OVERPASS_SERVERS[1])

    def test_four_attempts_on_http_502(self):
        client = PublicClient(__import__('pathlib').Path(__import__('tempfile').mkdtemp()))
        err = urllib.error.HTTPError('u', 502, 'Bad gateway', {}, None)
        with mock.patch('urllib.request.urlopen', side_effect=err) as op, mock.patch.object(providers.time, 'sleep'):
            with self.assertRaises(RuntimeError):
                client.get('https://example.org/x', {})
        self.assertEqual(op.call_count, 4)

    def test_html_error_page_is_retried_then_reported(self):
        client = PublicClient(__import__('pathlib').Path(__import__('tempfile').mkdtemp()))

        class Page:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                return b'<html>Server busy</html>'
        with mock.patch('urllib.request.urlopen', return_value=Page()) as op, mock.patch.object(providers.time, 'sleep'):
            with self.assertRaises(RuntimeError) as ctx:
                client.overpass('[out:json];')
        self.assertIn('non-JSON', str(ctx.exception))
        self.assertIn('overpass.kumi.systems', str(ctx.exception))
        self.assertEqual(op.call_count, 4)  # two attempts on the main server, one on each mirror

    def test_protected_kind(self):
        self.assertEqual(protected_kind({'leisure': 'nature_reserve'}), 'nature reserve')
        self.assertEqual(protected_kind({'boundary': 'protected_area', 'protect_class': '5'}), 'protected area (class 5)')
        self.assertIsNone(protected_kind({'natural': 'water'}))

    def test_water_inside_reserve_is_flagged(self):
        features, source = ProtectedClient([RELATION]).waterbodies([37.9, 113.9, 38.1, 114.1])
        p = features[0]['properties']
        self.assertEqual(p['protected_area']['name'], 'Test Reserve')
        self.assertEqual(p['environmental_status'], 'prohibited')
        self.assertIn('checked against 1', source['protected_check'])

    def test_protected_check_failure_is_reported_not_fatal(self):
        class Busy(FakeClient):
            def get(self, url, params, data=None, **kwargs):
                if b'nature_reserve' in (data or b''):
                    raise RuntimeError('Provider HTTP 502')
                return {'elements': self.elements, 'osm3s': {}}, {'retrieved_at': 'test'}
        features, source = Busy([RELATION]).waterbodies([37.9, 113.9, 38.1, 114.1])
        self.assertEqual(features[0]['properties']['protected_check'], 'unavailable')
        self.assertIn('unavailable', source['protected_check'])

    def test_ice_risk(self):
        idx = pd.date_range('2023-01-01', '2023-12-31 23:00', freq='h', tz='UTC')
        temp = pd.Series(np.where(idx.month.isin([1, 2, 12]), -10.0, 15.0), index=idx)
        power = pd.Series(100.0, index=idx)  # 0.1 MWh every hour
        r = ice_risk(temp, power)
        self.assertEqual(r['freezing_months'], [1, 2, 12])
        self.assertAlmostEqual(r['energy_mwh'], 0.1 * 24 * (31 + 28 + 31), places=1)
        self.assertIsNone(ice_risk(temp.clip(lower=1), power))


    def test_chat_excludes_protected_lake(self):
        import aquasolar.agent as A
        import aquasolar.chat as C
        import tempfile
        from pathlib import Path
        from aquasolar.chat import ChatService

        class Client(ProtectedClient):
            def weather(self, lat, lon, year, params, log):
                return A.synthetic_weather(lat, lon, year), {'name': 'synthetic'}

            def literature(self, query):
                return [], {'name': 'none'}
        svc = ChatService(Path(tempfile.mkdtemp()), model=None)
        svc.client = Client([RELATION])
        place = [{'name': 'Test', 'lat': 38.01, 'lon': 114.01, 'bbox': [0, 0, 0, 0]}]
        ev, chk, s = (lambda *a, **k: None), (lambda: None), {'artifacts': []}
        with mock.patch.object(C, 'locate', lambda plan, client: place), mock.patch.object(A, 'PublicClient', lambda cache: svc.client):
            found = svc.execute('search_waters', {'region': 'x', 'country': 'China', 'target': '1 MWp'}, ev, chk, s)
            self.assertEqual(found['candidates'], [])
            self.assertEqual(found['excluded_protected'][0]['inside'], 'nature reserve: Test Reserve')
            # Even if asked directly, the assessment excludes it and computes no energy.
            sid = found['search_id']
            out = svc.execute('assess_water', {'search_id': sid, 'site_id': 'osm-relation-99', 'target': '1 MWp'}, ev, chk, s)
        row = out['conclusions'][0]
        self.assertEqual(row['outcome'], 'Excluded: inside a mapped protected or heritage area')
        self.assertIsNone(row['annual_mwh'])


if __name__ == '__main__':
    unittest.main()
