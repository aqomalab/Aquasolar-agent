import unittest

from app import history_record


def run(**config):
    base = {'region': 'Putrajaya', 'source': 'import', 'mode': 'B', 'target_mwp': 1, 'prompt': ''}
    base.update(config)
    return {'id': 'a' * 32, 'created_at': '2026-12-13T12:00:00+00:00', 'config': base,
            'sites': [{'economics': {'npv': 1}}, {'economics': None}],
            'conclusions': [{'name': 'Lake A', 'modeled_project_mwp': 1, 'annual_mwh': 1354.6},
                            {'name': 'Lake B', 'modeled_project_mwp': None, 'annual_mwh': None}]}


class HistoryTests(unittest.TestCase):
    def test_origin_labels(self):
        self.assertEqual(history_record(run(prompt='Conversation tool assessment; x'))['origin'], 'chat')
        self.assertEqual(history_record(run(map_context={'boundaries_confirmed': True}))['origin'], 'workspace_map')
        self.assertEqual(history_record(run(source='live'))['origin'], 'workspace_search')
        self.assertEqual(history_record(run(source='demo'))['origin'], 'demo')
        self.assertEqual(history_record(run())['origin'], 'geojson')

    def test_headline_numbers(self):
        r = history_record(run())
        self.assertEqual(r['best'], {'name': 'Lake A', 'mwp': 1, 'annual_mwh': 1354.6})
        self.assertEqual((r['sites'], r['modeled_sites'], r['has_economics']), (2, 1, True))

    def test_regional_screening_has_no_target(self):
        self.assertIsNone(history_record(run(mode='A', target_mwp=5))['target_mwp'])

    def test_no_energy(self):
        r = run()
        r['conclusions'] = []
        self.assertIsNone(history_record(r)['best'])


if __name__ == '__main__':
    unittest.main()
