"""The downloaded report and hourly file are readable: local time, rounded numbers, no JSON dumps."""
import csv,tempfile,unittest
from pathlib import Path
from aquasolar.agent import Agent,validate_request,demo_features,synthetic_weather,report_markdown


class Fixture:
    def weather(self,lat,lon,year,params,log):return synthetic_weather(lat,lon,year),{'name':'Synthetic weather fixture'}
    def literature(self,*a):return [],{'name':'Fixture metadata'}


class ReadableReportTests(unittest.TestCase):
    def test_hourly_file_and_report(self):
        f=demo_features([2.85,101.6,3.05,101.8])[0]
        p=f['properties'];p['boundary_record']={'method':'synthetic test'}
        for key in ['eligible_area_m2','eligibility_evidence']:p.pop(key)
        cfg=validate_request({'source':'import','accept_assumptions':True,'geojson':{'type':'FeatureCollection','features':[f]},
            'map_context':{'boundaries_confirmed':True},'mode':'B','target_mwp':.01,'detail_limit':1,'country':'Malaysia'})
        with tempfile.TemporaryDirectory() as root:
            r=Agent(Path(root),lambda *a:None,client=Fixture()).run(cfg,'t')
            site=r['sites'][0]
            with open(Path(root)/'runs'/'t'/site['hourly_file'],encoding='utf-8') as fh:rows=list(csv.DictReader(fh))
            report=report_markdown(r)
        self.assertEqual(len(rows),8760)
        self.assertEqual(list(rows[0]),['local_time','timestamp_utc','ac_power_kw'])
        self.assertTrue(rows[0]['local_time'].endswith('+0800'))
        self.assertEqual(rows[0]['timestamp_utc'][11:16],'00:00')
        self.assertEqual(rows[0]['local_time'][11:16],'08:00')
        self.assertAlmostEqual(sum(float(x['ac_power_kw']) for x in rows)/1000,site['solar']['annual_mwh'],delta=.01)
        self.assertNotIn('```',report)
        self.assertNotIn('"name":',report)
        self.assertNotIn('User GeoJSON',report)
        self.assertIn('Water boundaries selected on the map',report)
        self.assertIn('| Jan | Feb |',report)
        self.assertNotRegex(report.split('## 19.')[0],r'\d\.\d{5,}')


if __name__=='__main__':unittest.main()


class ReportHtmlTests(unittest.TestCase):
    def test_markdown_subset_becomes_page(self):
        from aquasolar.agent import report_html
        md = "# Title\n\n## 1. Part\n\nText with **bold** & <tag> https://example.org/x\n\n| A | B |\n|---|---:|\n| x\\|y | 1.0 |\n\n- one\n- two\n\n1. first\n2. second\n"
        page = report_html(md)
        self.assertTrue(page.startswith('<!DOCTYPE html>'))
        for part in ('<h1>Title</h1>', '<h2>1. Part</h2>', '<b>bold</b>', '&amp; &lt;tag&gt;', '<a href="https://example.org/x">',
                     '<td>x|y</td>', '<td class=n>1.0</td>', '<ul><li>one</li><li>two</li></ul>', '<ol><li>first</li><li>second</li></ol>'):
            self.assertIn(part, page)
        self.assertNotIn('##', page)
        self.assertNotIn('<tag>', page)
