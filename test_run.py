from datetime import date,timedelta
import json,unittest
from run import ROOT,analyse,band,render,parse
class TestMonitor(unittest.TestCase):
 def test_robust_flat_history_floor(self):
  self.assertEqual(band([1,1,1,500,1],12),(1,12))
 def test_current_observation_excluded_from_reference_window(self):
  dates=[date(2020,1,1)+timedelta(days=i) for i in range(4)]
  s={d:(1.,5.) for d in dates};e={d:(1.,None) for d in dates};s[dates[3]]=(1.5,25.)
  d=analyse(s,e,window=3)
  self.assertEqual((d['spread_tested_dates'],d['alert_days']),(1,1))
  self.assertEqual(d['alerts'][0]['flags'],'spread+dispersion')
  self.assertEqual(d['alerts'][0]['spread_prior_median_bp'],0)
 def test_published_run(self):
  d=json.loads((ROOT/'report.json').read_text(encoding='utf-8'))
  self.assertEqual((d['matched_dates'],d['alert_days']),(2143,25))
  self.assertEqual(d['alert_counts'],{'spread':24,'dispersion':11})
  row=next(r for r in d['alerts'] if r['effective_date']=='2019-09-17')
  self.assertEqual(row['spread_bp'],295.0)
  self.assertEqual((ROOT/'index.html').read_text(encoding='utf-8'),render(d))
