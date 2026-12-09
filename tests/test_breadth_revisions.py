"""Regression tests for the actual 2026-12-07 McClellan A/D vintage incident.

Observed numbers 754/197 -> 754/1967 are historical case anchors.
Remaining synthetic dates are fixtures and not historical NYSE observations.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from mbss.collectors.revisions import audit_breadth_revision, MCCLELLAN_XLS
from mbss.collectors.quality import breadth_diagnostics
from mbss.pipeline import run


class BreadthRevisionTests(unittest.TestCase):
    def setUp(self):
        self.idx=pd.bdate_range(end='2026-12-07',periods=140)
        self.bad=pd.DataFrame({'advances':[80]*139+[754],
                               'declines':[20]*139+[197]},index=self.idx)
        self.fixed=self.bad.copy()
        self.fixed.loc[self.idx[-1],'declines']=1967
        self.last=str(self.idx[-1].date())

    def prior_csv(self,folder,frame,source=MCCLELLAN_XLS):
        rows=[]
        for date,row in frame.iterrows():
            for field in ('advances','declines'):
                rows.append({'dataset':'breadth','observation_date':str(date.date()),
                             'field':field,'source':source,
                             'original_value':row[field]})
        path=folder/'prior_observations.csv'
        pd.DataFrame(rows).to_csv(path,index=False)
        return path

    def write_input(self,folder,frame,publisher=None):
        folder.mkdir(parents=True)
        frame.rename_axis('date').to_csv(folder/'breadth.csv')
        (folder/'metadata.json').write_text(json.dumps({'breadth':{
            'source':MCCLELLAN_XLS,'retrieval_timestamp':'2026-12-08T01:00:00Z',
            'definition':'McClellan NYSE composite observed A/D',
            'adjustment_method':'none','review_status':'documented'}}))
        if publisher is not None:
            (folder/'publisher_page_snapshot.json').write_text(json.dumps({
               'status':'DOWNLOADED_REFERENCE_ONLY',
               'source':'https://www.mcoscillator.com/market_breadth_data/',
               'retrieval_timestamp':'2026-12-08T01:00:00Z',
               'date':self.last,'advances':publisher[0],
               'declines':publisher[1],'difference':publisher[0]-publisher[1],
               'raw_sha256':'e'*64
            }))

    def pipeline(self,input_path,output_path,prior=None):
        return run(input_path,output_path,as_of='2026-12-08T05:00:00Z',
                   start='2026-01-02',sessions_override=self.idx,
                   synthetic=True,bootstrap_draws=20,prior_observations=prior)

    def test_mismatch_masks_current_ratio_ema_and_c_window_not_raw_evidence(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            self.write_input(root/'inp',self.bad,publisher=(754,1967))
            r=self.pipeline(root/'inp',root/'out')
            q=json.loads((root/'out/data_quality.json').read_text())
            b=q['breadth_diagnostics']
            pub=json.loads((root/'out/publisher_page_reconciliation.json').read_text())
            self.assertEqual(pub['status'],'COUNTS_DIFFER_SAME_PUBLISHER')
            self.assertEqual(pub['delta_declines'],1770)
            self.assertEqual(b['status'],'PUBLISHER_MISMATCH_REFERENCE_SUPPRESSED')
            self.assertEqual(b['excluded_reference_dates'],[self.last])
            self.assertIsNone(b['advances'])
            self.assertIsNone(b['declines'])
            self.assertIsNone(b['breadth_ratio'])
            self.assertIsNone(b['zbt_ema10'])
            self.assertIsNone(b['expansion_days_10'])
            self.assertFalse(b['recent_10_complete'])
            self.assertEqual(b['consecutive_valid_sessions'],0)
            self.assertEqual(b['source_freshness'],'STALE')
            self.assertIn('PUBLISHER_COUNT_MISMATCH_REFERENCE_SUPPRESSED',
                          q['datasets']['breadth']['flags'])
            records=pd.read_csv(root/'out/observations.csv')
            actual=records[(records.dataset=='breadth') &
                           (records.field=='declines') &
                           (records.observation_date==self.last)]
            self.assertEqual(float(actual.original_value.iloc[0]),197)
            self.assertFalse(r['assessment']['SAFE_TO_ACT'])
            self.assertIn('PUBLISHER_MISMATCH_REFERENCE_SUPPRESSED',
                          (root/'out/latest.md').read_text())

    def test_prior_run_revision_detects_field_change_without_promoting_signal(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            prior=self.prior_csv(root,self.bad)
            r=audit_breadth_revision(prior,self.fixed,MCCLELLAN_XLS,self.idx[-1],
                                     previous_run_id='48017238924')
            self.assertEqual(r['status'],'REVISIONS_DETECTED')
            self.assertEqual(r['overlap_dates'],140)
            self.assertEqual(r['same_day_pairs_compared'],280)
            self.assertEqual(r['revised_dates'],[self.last])
            self.assertEqual(r['revisions'],[{
                'date':self.last,'field':'declines','prior_value':197,
                'current_value':1967,'delta_current_minus_prior':1770}])
            self.assertTrue(r['affected_latest_10_sessions'])
            self.assertFalse(r['safe_to_act'])
            self.write_input(root/'inp',self.fixed,publisher=(754,1967))
            result=self.pipeline(root/'inp',root/'out',prior)
            quality=json.loads((root/'out/data_quality.json').read_text())
            obs=quality['breadth_diagnostics']
            self.assertEqual(obs['status'],'REVISED_SOURCE_REFERENCE_ONLY')
            self.assertEqual(obs['declines'],1967)
            self.assertAlmostEqual(obs['breadth_ratio'],754/(754+1967))
            self.assertEqual(quality['breadth_revision_audit']['status'],
                             'REVISIONS_DETECTED')
            self.assertIn('HISTORICAL_COUNTS_REVISED',
                          quality['datasets']['breadth']['flags'])
            self.assertEqual(json.loads((root/'out/breadth_revision_audit.json').read_text())['revised_dates'],
                             [self.last])
            self.assertEqual(len(result['manifest']['prior_observations_sha256']),64)
            self.assertIn('197',(root/'out/latest.md').read_text())
            self.assertFalse(result['assessment']['SAFE_TO_ACT'])

    def test_missing_previous_run_is_not_mistaken_for_zero_revisions(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            p=audit_breadth_revision(root/'absent.csv',self.fixed,MCCLELLAN_XLS,self.idx[-1])
            self.assertEqual(p['status'],'PRIOR_RUN_UNAVAILABLE')
            self.assertEqual(p['overlap_dates'],0)
            self.assertFalse(p['has_revisions'])
            invalid=self.prior_csv(root,self.bad,source='https://unknown.example')
            p=audit_breadth_revision(invalid,self.fixed,MCCLELLAN_XLS,self.idx[-1])
            self.assertEqual(p['status'],'PRIOR_OBSERVATIONS_INVALID')
            self.assertFalse(p['eligible_for_signal'])

    def test_unaffected_same_publisher_reference_keeps_research_indicators(self):
        b=breadth_diagnostics(self.fixed,self.idx,self.idx[-1])
        self.assertEqual(b['status'],'UNVERIFIED_REFERENCE_ONLY')
        self.assertEqual(b['declines'],1967)
        self.assertAlmostEqual(b['breadth_ratio'],754/2721)
        self.assertTrue(b['recent_10_complete'])
        self.assertIsNotNone(b['expansion_days_10'])

    def test_interior_conflict_resets_ema_and_window_no_backfill(self):
        bad=self.fixed.copy()
        day=self.idx[-4]
        r=breadth_diagnostics(bad,self.idx,self.idx[-1],excluded_dates=[day])
        self.assertEqual(r['status'],'PUBLISHER_MISMATCH_REFERENCE_SUPPRESSED')
        self.assertEqual(r['consecutive_valid_sessions'],3)
        self.assertIsNone(r['expansion_days_10'])
        self.assertIsNone(r['zbt_ema10'])
        self.assertFalse(r['recent_10_complete'])


if __name__=='__main__':
    unittest.main()
