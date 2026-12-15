"""Agent integration tests with explicit synthetic fixtures and injected provider failures."""
import tempfile
import unittest
from pathlib import Path
from aquasolar.agent import Agent, demo_features, report_markdown, validate_request


def request(**kwargs):
    return validate_request({"source":"demo","accept_assumptions":True,"detail_limit":1,**kwargs})


class AgentTests(unittest.TestCase):
    def run_agent(self, config, client=None):
        events=[]
        with tempfile.TemporaryDirectory() as directory:
            r=Agent(Path(directory),lambda *x:events.append(x),client=client).run(config,"test-run")
        return r,events

    def test_assumptions_must_be_acknowledged(self):
        with self.assertRaises(ValueError):
            validate_request({})

    def test_countrywide_bbox_rejected(self):
        with self.assertRaises(ValueError):
            request(bbox=[1,100,8,118])

    def test_mode_from_natural_language(self):
        c=request(mode="auto",prompt="Find sites for 50 MWp")
        self.assertEqual(c["mode"],"B")
        self.assertEqual(c["target_mwp"],50)

    def test_demo_does_not_issue_real_shortlist(self):
        r,events=self.run_agent(request())
        self.assertEqual(len(r["sites"]),7)
        self.assertEqual(r["construction_recommendations"],[])
        self.assertEqual(r["desktop_shortlist_ids"],[])
        self.assertEqual(len(r["detailed_site_ids"]),1)
        self.assertTrue(any("SYNTHETIC" in w for w in r["warnings"]))
        self.assertTrue(events)

    def test_prohibited_site_never_ranked(self):
        r,_=self.run_agent(request())
        self.assertNotIn("synthetic-4",r["investigation_priority_ids"])

    def test_missing_grid_is_review_not_pass(self):
        r,_=self.run_agent(request())
        self.assertEqual(next(x for x in r["sites"] if x["id"]=="synthetic-2")["status"],"needs_review")

    def test_impossible_mode_b_not_filled(self):
        r,_=self.run_agent(request(mode="B",target_mwp=10000))
        self.assertEqual(r["counts"]["excluded"],7)
        self.assertEqual(r["investigation_priority_ids"],[])

    def test_data_failure_returns_partial_report(self):
        class FailingClient:
            def waterbodies(self,*args): raise RuntimeError("fixture outage")
            def literature(self,*args): raise RuntimeError("fixture outage")
        r,events=self.run_agent(request(source="live"),FailingClient())
        self.assertEqual(r["status"],"partial")
        self.assertEqual(r["sites"],[])
        self.assertTrue(any(e[0]=="Replan" for e in events))

    def test_duplicate_ids_ignored(self):
        features=demo_features([2.85,101.6,3.05,101.8])[:1]
        class NoNetwork:
            def weather(self,*a): raise RuntimeError("offline fixture")
            def literature(self,*a): return [],{}
        r,_=self.run_agent(request(source="import",geojson={"type":"FeatureCollection","features":features*2}),NoNetwork())
        self.assertEqual(len(r["sites"]),1)

    def test_report_has_all_sections(self):
        r,_=self.run_agent(request(mode="B",target_mwp=10000))
        report=report_markdown(r)
        self.assertEqual(report.count("\n## "),20)
        self.assertIn("No construction approvals",report)

    def test_cancel_stops_tools(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(InterruptedError):
                Agent(Path(directory),lambda *x:None,lambda:True).run(request(),"cancel")


if __name__=="__main__":
    unittest.main()
