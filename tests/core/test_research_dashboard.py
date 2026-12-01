"""F6.2 read-only research report projections and UI routing (no Streamlit needed)."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from system.frontend.demo_ui.research_data import (
    discover_reports, model_rows, matrix_data, family_rows, budget_rows, selection_rows,
    paired_rows, diagnostic_projection, job_elapsed, percent, count)

ROOT=Path(__file__).resolve().parents[2]
REPORTS=ROOT/'system/reports'


def load(name):
    return json.loads((REPORTS/name).read_text(encoding='utf-8'))


class ResearchDashboardTests(unittest.TestCase):
    def test_discovery_existing_and_new_report_paths(self):
        reports,issues=discover_reports(REPORTS)
        kinds={r.kind for r in reports}
        self.assertTrue({'Panel evaluation','Query selection','Release comparison','Dataset audit','Reference overlap','Offline diagnostics','Historical evaluation','Harness validation'} <= kinds)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); (p/'future').mkdir()
            (p/'future/new_version.json').write_text(json.dumps({'test_metrics':{},'selected_panel':[]}),encoding='utf-8')
            (p/'bad.json').write_text('{',encoding='utf-8'); (p/'other.json').write_text('{}',encoding='utf-8')
            r,e=discover_reports(p)
            self.assertEqual([(x.source,x.kind) for x in r],[('future/new_version.json','Panel evaluation')]); self.assertEqual(len(e),2)
            self.assertEqual(discover_reports(p/'absent')[0],[])

    def test_invalid_and_oversize_report(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); (p/'big.json').write_text('{} '*10,encoding='utf-8')
            with patch('system.frontend.demo_ui.research_data.MAX_BYTES',5):
                r,e=discover_reports(p)
            self.assertFalse(r); self.assertEqual(len(e),1)

    def test_symlink_is_not_read(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); (p/'reports').mkdir(); target=p/'outside.json'; target.write_text('{"test_metrics":{},"selected_panel":[]}',encoding='utf-8')
            try: (p/'reports'/'link.json').symlink_to(target)
            except (OSError,NotImplementedError): self.skipTest('Symlinks unavailable on this platform')
            r,e=discover_reports(p/'reports'); self.assertFalse(r); self.assertEqual(len(e),1)

    def test_real_panel_metrics_and_model_counts(self):
        d=load('rf_panel_experiment/heldout_results.json'); m=d['test_metrics']; rows=model_rows(m)
        self.assertEqual(len(rows),17); self.assertEqual(sum(r['Cases'] for r in rows),102)
        self.assertEqual(sum(r['Correct'] for r in rows),94)
        self.assertEqual(next(r['Cases'] for r in rows if r['Model']=='claude-haiku-5.5'),6)
        self.assertEqual(percent(m['accuracy']),'92.16%'); self.assertEqual(d['pipeline_metrics']['accepted'],0)

    def test_matrix_orientation_missing_and_undefined(self):
        m={'labels':['a','b','__no_prediction__'],'confusion_matrix':[[1,2,1],[0,0,2],[0,0,0]]}
        rows=model_rows(m); self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['Recall'],.25); self.assertEqual(rows[0]['Precision'],1)
        self.assertEqual(rows[1]['Recall'],0)
        fam=family_rows(m,{'a':'one','b':'two'}); self.assertEqual(fam[0]['Cases'],4); self.assertEqual(fam[0]['Family recall'],.25)
        self.assertEqual(family_rows(m,{'a':'one'}),[])
        for bad in ({},{'labels':['a'],'confusion_matrix':[[1,2]]},{'labels':['a'],'confusion_matrix':[[-1]]},{'labels':['a','a'],'confusion_matrix':[[1,2],[1,2]]}):
            self.assertIsNone(matrix_data(bad)); self.assertEqual(model_rows(bad),[])
        self.assertEqual(percent(None),'Unavailable'); self.assertEqual(percent(float('nan')),'Unavailable'); self.assertIsNone(count(True))

    def test_query_budget_and_greedy_rounds(self):
        rows=budget_rows(load('rf_panel_experiment/heldout_results.json'))
        self.assertEqual(len(rows),6); self.assertEqual([r['Probes'] for r in rows if r['Selected']],[5]); self.assertAlmostEqual(rows[4]['Test accuracy'],94/102)
        rounds=selection_rows(load('rf_panel_experiment/six_probe_selection.json'))
        self.assertEqual(len(rounds),21); self.assertEqual(sum(r['Selected'] for r in rounds),6)
        self.assertEqual(next(r['Added probe'] for r in rounds if r['Selected'] and r['Round']==1),'I2')

    def test_paired_comparison_not_cross_report(self):
        d=load('rf_release_comparison_validation.json'); full=paired_rows(d); shared=paired_rows(d,shared=True)
        self.assertEqual([r['Cases'] for r in full],[51,51]); self.assertEqual([r['Correct'] for r in full],[49,3])
        self.assertEqual([r['Cases'] for r in shared],[15,15]); self.assertEqual([r['Correct'] for r in shared],[15,3]); self.assertEqual(paired_rows({}),[])

    def test_diagnostics_drops_private_data(self):
        d=load('frontend_offline_replay.json'); d['ui_result']['chat_turn']={'prompt':'SECRET','reply':'PRIVATE'}
        d['ui_result']['method_candidates'][0]['diagnostics']={'raw':'SECRET'}
        p=diagnostic_projection(d); self.assertEqual(p['additional_queries'],6); self.assertEqual(p['judge'],'mock')
        self.assertNotIn('SECRET',str(p)); self.assertNotIn('PRIVATE',str(p)); self.assertEqual(len(p['methods']),3)
        self.assertEqual(job_elapsed({'started_at':'2026-11-30T00:00:00+00:00','finished_at':'2026-11-30T00:00:02+00:00'}),2)
        self.assertIsNone(job_elapsed({}))

    def test_navigation_separate(self):
        s=(ROOT/'system/frontend/demo_ui/app.py').read_text(encoding='utf-8')
        self.assertIn("if mode=='Research dashboard':\n    show_research(ROOT,catalog,token)",s)
        self.assertIn("elif mode=='Monitored deployments':",s)

class UIContractTests(unittest.TestCase):
    """Exercise page routing and projections with a Streamlit call recorder, not a browser."""
    def setUp(self):
        import importlib.util
        import sys
        from unittest.mock import MagicMock
        self.st=MagicMock()
        self.st.expander.return_value.__enter__.return_value=None
        self.st.columns.side_effect=lambda n:[MagicMock() for _ in range(n)]
        self.st.selectbox.side_effect=lambda label, options, **kwargs: options[0]
        self.st.checkbox.return_value=False
        self.st.button.return_value=False
        self.st.text_input.return_value='test-job'
        self.st.radio.side_effect=lambda label, options, **kwargs: options[0]
        spec=importlib.util.spec_from_file_location('research_view_test_copy',ROOT/'system/frontend/demo_ui/research_view.py')
        self.view=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{'streamlit':self.st}): spec.loader.exec_module(self.view)
        from system.fingerprinting.model_catalog import ModelCatalog
        self.catalog=ModelCatalog.from_file(ROOT/'system/catalog/models.json')

    def test_every_stored_report_renders_without_network(self):
        reports,_=discover_reports(REPORTS)
        with patch.object(self.view,'DemoAPI') as api:
            for report in reports:
                with self.subTest(source=report.source):
                    self.st.warning.reset_mock()
                    self.st.radio.side_effect=lambda label,options,**kw: 'Experiment history' if label=='Research section' else options[0]
                    self.st.selectbox.side_effect=lambda label,options,**kw: report.source if label=='Stored report' else options[0]
                    self.view.show_research(ROOT/'system',self.catalog,'')
                    self.assertFalse(any('incompatible' in str(c).lower() for c in self.st.warning.call_args_list))
            api.assert_not_called()

    def test_live_diagnostic_explicit_get_only_and_no_chat_text(self):
        self.st.radio.side_effect=lambda label,options,**kw:'Diagnostics' if label=='Research section' else options[0]
        self.st.button.return_value=True
        d=load('frontend_offline_replay.json'); d['ui_result']['chat_turn']={'prompt':'PRIVATE-PROMPT','reply':'PRIVATE-REPLY'}
        with patch.object(self.view,'DemoAPI') as api:
            api.return_value.poll.return_value={'status':'completed','result':d,'started_at':'2026-11-30T00:00:00+00:00','finished_at':'2026-11-30T00:00:02+00:00'}
            self.view.show_research(ROOT/'system',self.catalog,'test-token')
            api.return_value.poll.assert_called_once_with('test-job','test-token')
            self.assertEqual(len(api.return_value.method_calls),1)
            self.assertNotIn('PRIVATE-PROMPT',str(self.st.mock_calls)); self.assertNotIn('PRIVATE-REPLY',str(self.st.mock_calls))

if __name__=='__main__': unittest.main()
