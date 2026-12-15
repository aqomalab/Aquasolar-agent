import tempfile
import unittest
from pathlib import Path

from aquasolar.providers import PublicClient, relation_polygon
from aquasolar.science import area_m2
from aquasolar.workflow import discover


def pts(*xy):
    return [{'lon': x, 'lat': y} for x, y in xy]


# A 0.02 x 0.02 degree reservoir whose outer ring is split into two ways, with a 0.01 x 0.01 island.
OUTER_A = pts((114.00, 38.00), (114.02, 38.00), (114.02, 38.02))
OUTER_B = pts((114.02, 38.02), (114.00, 38.02), (114.00, 38.00))
ISLAND = pts((114.005, 38.005), (114.015, 38.005), (114.015, 38.015), (114.005, 38.015), (114.005, 38.005))
RELATION = {'type': 'relation', 'id': 99, 'tags': {'natural': 'water', 'water': 'reservoir', 'name': 'Test Reservoir'},
            'members': [{'type': 'way', 'role': 'outer', 'geometry': OUTER_A},
                        {'type': 'way', 'role': 'outer', 'geometry': OUTER_B},
                        {'type': 'way', 'role': 'inner', 'geometry': ISLAND}]}
SQUARE = [(114.00, 38.00), (114.02, 38.00), (114.02, 38.02), (114.00, 38.02), (114.00, 38.00)]
DUPLICATE_WAY = {'type': 'way', 'id': 7, 'tags': {'natural': 'water'}, 'nodes': [1, 2, 3, 4, 1], 'geometry': pts(*SQUARE)}
POND = {'type': 'way', 'id': 8, 'tags': {'natural': 'water'}, 'nodes': [1, 2, 3, 4, 1],
        'geometry': pts((114.05, 38.05), (114.051, 38.05), (114.051, 38.051), (114.05, 38.051), (114.05, 38.05))}


class FakeClient(PublicClient):
    def __init__(self, elements):
        super().__init__(Path(tempfile.mkdtemp()))
        self.elements = elements

    def get(self, url, params, data=None, **kwargs):
        return {'elements': self.elements, 'osm3s': {}}, {'retrieved_at': 'test'}


class MultipolygonTests(unittest.TestCase):
    def test_split_ring_with_island(self):
        g = relation_polygon(RELATION)
        self.assertEqual(g['type'], 'Polygon')
        full = area_m2({'type': 'Polygon', 'coordinates': [SQUARE]})
        self.assertAlmostEqual(area_m2(g) / full, 0.75, places=2)  # the island (a quarter) is removed

    def test_open_ring_is_not_guessed(self):
        broken = dict(RELATION, members=[{'type': 'way', 'role': 'outer', 'geometry': OUTER_A}])
        self.assertIsNone(relation_polygon(broken))

    def test_provider_returns_relation_and_drops_duplicate_way(self):
        features, source = FakeClient([RELATION, DUPLICATE_WAY, POND]).waterbodies([37.9, 113.9, 38.1, 114.1])
        ids = sorted(f['properties']['id'] for f in features)
        self.assertEqual(ids, ['osm-relation-99', 'osm-way-8'])
        self.assertIn('relation', source['query'])
        self.assertIn('river', source['query'])  # river courses excluded from relation search

    def test_crossing_lake_kept_whole_and_flagged(self):
        # Search box covers only the western half of the reservoir.
        out = discover({'bbox': [37.99, 113.99, 38.03, 114.01], 'country': 'China'}, FakeClient([RELATION]))
        self.assertEqual(len(out['features']), 1)
        p = out['features'][0]['properties']
        self.assertTrue(p['extends_beyond_window'])
        self.assertEqual(p['boundary_record']['method'], 'OSM multipolygon relation')
        full = area_m2({'type': 'Polygon', 'coordinates': [SQUARE]})
        self.assertAlmostEqual(p['preview']['area_m2'] / full, 0.75, places=2)  # not clipped


if __name__ == '__main__':
    unittest.main()
