import tempfile
import unittest
from pathlib import Path
from aquasolar.workflow import parse_task,locate,measure,discover,validate_window
from aquasolar.agent import Agent,validate_request,demo_features,synthetic_weather,report_markdown

class WorkflowTests(unittest.TestCase):
    def test_chinese_request(self):
        p=parse_task({'prompt':'帮我在雪兰莪寻找适合10MWp的水域'})
        self.assertEqual((p['region'],p['country'],p['target_mwp'],p['mode']),('Selangor','Malaysia',10,'B'))

    def test_malay_request_kw(self):
        p=parse_task({'prompt':'Cari tasik di Selangor untuk projek 5000 kWp'})
        self.assertEqual(p['target_mwp'],5)

    def test_free_location_and_override(self):
        self.assertEqual(parse_task({'prompt':'Find lakes in Ipoh for 2 MWp'})['region'],'Ipoh')
        self.assertEqual(parse_task({'prompt':'Find lakes','region':'Taiping'})['region'],'Taiping')

    def test_missing_location_not_invented(self):
        p=parse_task({'prompt':'Find a lake for 5 MWp'})
        self.assertTrue(p['needs_region'])

    def test_conflicting_targets(self):
        with self.assertRaises(ValueError):parse_task({'prompt':'Selangor 5 MWp or 10 MWp'})

    def test_china_alias_and_regional_mode(self):
        p=parse_task({'prompt':'找合肥的水体'})
        self.assertEqual(p['country'],'China');self.assertEqual(p['mode'],'A')

    def test_geocoder_box_never_becomes_water_polygon(self):
        class Fixture:
            def get(self,url,params):
                assert params['countrycodes']=='my'
                return [{'boundingbox':['2','4','100','102'],'lat':'3','lon':'101','display_name':'Fixture region'}],{'url':url}
        places=locate(parse_task({'prompt':'Selangor 5 MWp'}),Fixture())
        self.assertNotIn('geometry',places[0]);self.assertEqual(places[0]['bbox'],[2,100,4,102])

    def test_polygon_measurement_and_target_fit(self):
        f=demo_features([2.85,101.6,3.05,101.8])[0]
        m=measure({'geometry':f['geometry'],'target_mwp':10000})
        self.assertGreater(m['area_m2'],0);self.assertFalse(m['target_fits_scenario'])
        self.assertAlmostEqual(m['scenario_capacity_mwp'],m['area_m2']*.5*.1*100/1e6)

    def test_invalid_drawn_boundary_rejected(self):
        with self.assertRaises(ValueError):measure({'geometry':{'type':'Polygon','coordinates':[[[101,3],[101.1,3.1],[101.1,3],[101,3.1],[101,3]]]}})

    def test_search_window_limit(self):
        with self.assertRaises(ValueError):validate_window({'bbox':[2,100,4,102]})

    def test_discovery_retains_provenance_and_drops_cross_window(self):
        class Fixture:
            def waterbodies(self,b):return demo_features(b),{'retrieved_at':'fixture','sha256':'fixture-hash','query':'fixture'}
        r=discover({'bbox':[2.85,101.6,3.05,101.8]},Fixture())
        self.assertEqual(len(r['features']),7)
        self.assertEqual(r['features'][0]['properties']['boundary_record']['sha256'],'fixture-hash')
        self.assertIn('google.com/maps/search/',r['features'][0]['properties']['google_url'])

    def test_confirmation_required(self):
        with self.assertRaises(ValueError):validate_request({'source':'import','accept_assumptions':True,'map_context':{'boundaries_confirmed':False}})

    def test_end_to_end_selected_polygon_and_conclusion(self):
        f=demo_features([2.85,101.6,3.05,101.8])[0]
        # Synthetic fixture for API behavior only, not evidence about an actual lake.
        p=f['properties'];p['boundary_record']={'method':'synthetic test','confirmed_at':'fixture'}
        for key in ['eligible_area_m2','eligibility_evidence']:p.pop(key)
        p['grid_status']='unknown'
        class Fixture:
            def weather(self,lat,lon,year,params,log):return synthetic_weather(lat,lon,year),{'name':'Synthetic weather fixture'}
            def literature(self,*a):return [],{'name':'Fixture metadata'}
        cfg=validate_request({'source':'import','accept_assumptions':True,'geojson':{'type':'FeatureCollection','features':[f]},'map_context':{'boundaries_confirmed':True},'mode':'B','target_mwp':.01,'detail_limit':1})
        with tempfile.TemporaryDirectory() as root:
            r=Agent(Path(root),lambda *a:None,client=Fixture()).run(cfg,'test')
            self.assertEqual(r['sites'][0]['status'],'needs_review')
            self.assertGreater(r['conclusions'][0]['annual_mwh'],0)
            self.assertEqual(r['construction_recommendations'],[])
            self.assertEqual(r['sites'][0]['boundary_record']['method'],'synthetic test')
            self.assertIn('Map workflow and boundary records',report_markdown(r))
            cfg['target_mwp']=10000
            r=Agent(Path(root),lambda *a:None,client=Fixture()).run(cfg,'impossible')
            self.assertEqual(r['detailed_site_ids'],[])
            self.assertEqual(r['conclusions'][0]['outcome'],'Target exceeds the current area scenario')

if __name__=='__main__':unittest.main()
