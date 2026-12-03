"""Streamlit research page; read-only reports and opt-in owner-scoped job GET."""
from pathlib import Path
import pandas as pd
import streamlit as st
import yaml
from system.frontend.demo_ui.style import heatmap_style
from system.frontend.demo_ui.backend import DemoAPI, DemoAPIError
from system.frontend.demo_ui.research_data import (
    discover_reports, obj, seq, percent, count, number, matrix_data, model_rows,
    family_rows, budget_rows, selection_rows, paired_rows, diagnostic_projection, job_elapsed, selected_first_pass)


def table(rows, rates=()):
    if not rows:
        st.info('No compatible data recorded for this section.'); return
    st.dataframe([{k:percent(v) if k in rates else v for k,v in row.items()} for row in rows],
                 use_container_width=True, hide_index=True)


def metric(label, value):
    st.metric(label, 'Unavailable' if value is None else value)


def metadata(d):
    fields=('artifact_id','artifact_manifest_sha256','dataset_id','dataset_manifest_sha256','split_id',
            'split_manifest_sha256','partition','case_unit','status','created_at','created_utc','run_id',
            'independent_holdout_certified','unknown_family_evaluated','target_api_calls','judge_provider')
    table([{'Field':k,'Recorded value':str(d[k])} for k in fields if k in d])
    for key in ('note','warning','limitation','methodology'):
        if isinstance(d.get(key),str): st.caption(d[key])
    for key in ('limitations','warnings'):
        for text in seq(d.get(key)):
            if isinstance(text,str): st.caption(text)


def matrix_view(m,catalog,key):
    valid=matrix_data(m)
    if not valid:
        st.info('No valid labeled confusion matrix in this report.'); return
    labels, matrix=valid
    st.subheader('Per-model performance')
    rows=model_rows(m)
    target=st.selectbox('Inspect a model', ['All models']+[r['Model'] for r in rows],key=key+'_model')
    chosen=rows if target=='All models' else [r for r in rows if r['Model']==target]
    table(chosen,('Precision','Recall','F1'))
    if target=='All models' and rows:
        st.bar_chart(pd.DataFrame(rows).set_index('Model')[['Recall','Precision']])
    elif target!='All models':
        idx=labels.index(target)
        table([{'Predicted model':label,'Cases':n} for label,n in zip(labels,matrix[idx]) if n])
    st.caption('Chart values are fractions (1 = 100%). Rates computed from the recorded confusion matrix. Undefined rates are unavailable. Small support limits conclusions.')
    st.subheader('Confusion matrix')
    normalize=st.checkbox('Normalize by actual model (row %)',key=key+'_normalize')
    df=pd.DataFrame(matrix,index=labels,columns=labels)
    df.index.name='Actual model'; df.columns.name='Predicted model'
    if normalize:
        df=df.div(df.sum(axis=1).replace(0,float('nan')),axis=0)*100
    # Styler needs no plotting library; show counts as a heatmap in the table.
    values=df.round(1) if normalize else df
    vmax=values.max().max()
    def shade(column):
        return [heatmap_style(float(v), float(vmax))
                if pd.notna(v) and v > 0 and vmax > 0 else '' for v in column]
    st.dataframe(values.style.apply(shade),use_container_width=True)
    st.caption('Rows = actual labels; columns = candidate labels. Counts (or row percentages), not accepted identities. __no_prediction__ denotes missing candidates when present.')
    families=family_rows(m,{mid:catalog.get(mid).family_id for mid in catalog.model_ids})
    if families:
        st.subheader('Family-level recall')
        table(families,('Family recall',))
        st.caption('Aggregated using the current catalog family mapping; historical mappings may differ.')


def panel(d,catalog,key):
    m=obj(d.get('test_metrics')); pm=obj(d.get('pipeline_metrics'))
    if d.get('mock_only') is True or d.get('judge_provider')=='mock':
        st.info('Mock-only diagnostic: identification accuracy is not displayed.'); return
    st.info('Offline reconstructed panel evaluation (test partition). Candidate metrics, not confirmed identity accuracy.')
    a,b,c,e=st.columns(4)
    a.metric('Candidate accuracy',percent(m.get('accuracy'))); b.metric('Family accuracy',percent(d.get('family_accuracy')))
    c.metric('Macro F1',percent(m.get('macro_f1'))); e.metric('Test traces',str(count(m.get('traces'))) if count(m.get('traces')) is not None else 'Unavailable')
    st.caption(f"Accepted identities: {pm.get('accepted','Unavailable')} • Unresolved: {pm.get('unresolved','Unavailable')}")
    st.write('Selected probe panel:', ', '.join(str(x) for x in seq(d.get('selected_panel'))) or 'Unavailable')
    matrix_view(m,catalog,key)
    st.subheader('Query-budget experiment')
    rows=budget_rows(d)
    if rows:
        st.line_chart(pd.DataFrame(rows).set_index('Probes')[['Validation accuracy','Test accuracy']])
        table(rows,('Validation accuracy','Test accuracy'))
        st.caption('Chart values are fractions (1 = 100%). Frozen prefixes; selected flag comes from the report. Validation may inform selection; do not tune on test results.')
    else: st.info('No budget experiment recorded.')


def selection(d,key):
    st.info('Greedy query search: offline validation only; not adaptive live querying.')
    st.write('Objective:',str(d.get('objective','Unavailable')))
    a,b,c=st.columns(3); a.metric('Pool size',len(seq(d.get('candidate_pool')))); b.metric('Training traces',str(d.get('train_traces','Unavailable'))); c.metric('Validation traces',str(d.get('validation_traces','Unavailable')))
    st.write('Selected order:', ' → '.join(str(x) for x in seq(d.get('selected_panel'))))
    rows=selection_rows(d)
    rounds=sorted({r['Round'] for r in rows if r['Round'] is not None})
    if rounds:
        selected_round=st.selectbox('Selection round',rounds,key=key+'_round')
        table([r for r in rows if r['Round']==selected_round],('Validation accuracy','Macro F1'))
    table([r for r in rows if r['Selected']],('Validation accuracy','Macro F1'))
    st.caption('Selected rows reflect the recorded greedy strategy; the deployed panel can be a shorter prefix.')


def release(d,catalog,key):
    st.warning('Historical paired release evidence, not publication approval. Source hashes may be stale after code changes. Different label coverage and query budgets affect interpretation.')
    if d.get('mock_only') is True or d.get('judge_provider')=='mock':
        st.info('Mock-only diagnostic: identification accuracy is not displayed.'); return
    st.write('Partition:',str(d.get('partition','Unavailable')), '• Case unit:',str(d.get('case_unit','Unavailable')))
    st.caption(f"Complete partition: {d.get('complete_partition','Unavailable')} • Evaluated/available cases: {d.get('evaluated_cases','?')}/{d.get('available_cases','?')}")
    cohort=st.radio('Comparison cohort',['Full recorded cohort','Shared supported labels'],key=key+'_cohort',horizontal=True)
    shared=cohort.startswith('Shared'); rows=paired_rows(d,shared=shared)
    table(rows,('Candidate accuracy','Macro F1','Coverage'))
    if rows: st.bar_chart(pd.DataFrame(rows).set_index('Role')[['Candidate accuracy','Macro F1','Coverage']])
    with st.expander('Recorded artifact manifests'):
        table([{'Role':role,'Artifact':obj(d.get(role)).get('artifact_id'),'Manifest SHA-256':obj(d.get(role)).get('manifest_sha256')} for role in ('candidate','baseline') if obj(d.get(role))])
    if shared: st.write('Shared labels:', ', '.join(seq(obj(d.get('shared_label_comparison')).get('shared_labels'))))
    coverage=obj(d.get('coverage'))
    for k in ('candidate_missing_models','candidate_untested_models','baseline_missing_models'):
        if k in coverage: st.write(k.replace('_',' ').capitalize()+':', ', '.join(str(x) for x in seq(coverage[k])) or 'None recorded')
    role=st.radio('Inspect classifier matrix',['candidate','baseline'],key=key+'_role',horizontal=True)
    m=obj(obj(d.get('shared_label_comparison')).get(role)) if shared else obj(obj(d.get(role)).get('metrics'))
    matrix_view(m,catalog,key+'_release')


def audit(d):
    m=obj(d.get('summary')); st.info('Dataset inventory / eligibility audit; not classifier accuracy.')
    st.write('Eligibility policy:',str(d.get('eligibility_policy','Historical default; not specified in report')))
    table([{'Metric':k,'Count':count(m.get(k))} for k in ('records','eligible','blank_without_error','recorded_errors','distinct_prompt_ids','model_count','family_count')])
    table([{'Model':k,'Eligible':count(obj(v).get('eligible')),'Eligible prompts':count(obj(v).get('eligible_prompt_ids')),'Recorded errors':count(obj(v).get('recorded_error'))} for k,v in obj(m.get('by_model')).items()])


def overlap(d):
    st.warning('Recorded reference overlap audit; independent holdout certification must not be inferred.')
    for ref in seq(d.get('references')):
        ref=obj(ref); st.write('Reference:',str(ref.get('reference','Unavailable')))
        metric('Shared record IDs',count(ref.get('shared_record_ids')))
        table([{'Partition':k,'Shared records':count(obj(v).get('shared_record_ids')),'Shared prompt IDs':len(seq(obj(v).get('shared_prompt_ids')))} for k,v in obj(ref.get('by_partition')).items()])


def diagnostic(result):
    p=diagnostic_projection(result)
    st.caption(f"Provider: {p['provider']} • Judge: {p['judge']} • Additional query attempts recorded: {p['additional_queries']} • Agreement: {p['agreement']}")
    table(p['methods'])
    st.warning('Raw method scores are not calibrated confidence or measured accuracy. Mock judges do not provide real identification. No identity is confirmed.')


def historical(d,kind):
    st.info('Historical evidence; not directly comparable to the current probe-only live pipeline.')
    if kind=='Harness validation':
        st.warning('Mock/diagnostic validation is not identification accuracy.' if d.get('judge_provider')=='mock' else 'Inspect the recorded evaluation protocol before drawing accuracy conclusions.')
        table([{'Metric':k,'Count':count(d.get(k))} for k in ('cases','available_cases','errors','accepted','handoffs','blank_probe_observations','target_api_calls')])
    elif kind=='Historical evaluation':
        m=obj(d.get('metrics')); mock=(d.get('status') not in (None,'completed') or (count(m.get('mock_judge_attempts')) or 0)>0 or d.get('judge_provider')=='mock')
        if mock: st.warning('Incomplete or diagnostic-only report; accuracy suppressed.')
        rows=[]
        for method,entry in obj(m.get('by_method')).items():
            entry=obj(entry); rows.append({'Method':method,'Attempted':count(entry.get('attempted')),'Candidates':count(entry.get('candidate_predictions')),'Candidate accuracy':None if mock else number(entry.get('candidate_top1_accuracy'),probability=True),'Accepted':count(entry.get('accepted')),'Errors':count(entry.get('errors'))})
        table(rows,('Candidate accuracy',))
        table([{'Metric':k,'Value':str(v)} for k,v in m.items() if type(v) in (int,float) and (not mock or ('accuracy' not in k and 'coverage' not in k))])
    elif kind=='Stage 1 historical study':
        st.caption('Disabled Stage 1; paired scenarios may reuse the same response.')
        table([{'Approach':k,'Cases':count(obj(v).get('n_cases')),'Verification accuracy':number(obj(v).get('verification_decision_accuracy'),probability=True),'Model accuracy on predicted':number(obj(v).get('model_accuracy_on_predicted'),probability=True)} for k,v in obj(d.get('results')).items()],('Verification accuracy','Model accuracy on predicted'))
    elif kind=='Legacy RF export':
        table([{'Test rows':count(d.get('test_rows')),'Held-out accuracy':number(d.get('heldout_accuracy'),probability=True),'Macro F1':number(d.get('heldout_macro_f1'),probability=True)}],('Held-out accuracy','Macro F1'))
    elif kind=='Training run':
        st.write('Methods:',', '.join(str(x) for x in seq(d.get('methods')))); st.write('Prompt set:',str(d.get('prompt_set_version','Unavailable')))
        st.caption('Training metadata only; does not establish candidate quality or activation.')
    elif kind=='Experiment summary':
        st.write('Recorded cases:',str(obj(d.get('dataset')).get('cases','Unavailable')))
        st.caption('See individual evaluation reports for method-specific metrics.')


def show_research(root: Path,catalog,token):
    st.header('Research dashboard')
    st.caption('Read-only historical evaluation evidence. No training, publication, or target/judge calls. Separate from the chatbot.')
    reports, issues=discover_reports(root/'reports')
    with st.expander('Sequential live-review profile (configuration snapshot)'):
        st.caption('Reads the shipped YAML only, not the running worker. A selected method is not necessarily validated or executing; Harness requires a real authorized judge to produce real candidates.')
        try:
            profile=yaml.safe_load((root/'config/experiments/live_sequential_v311.yaml').read_text(encoding='utf-8'))
            st.write('Stage 1 enabled:',str(obj(obj(profile).get('stage1')).get('enabled','Unavailable')))
            table([{'Adapter':obj(m).get('adapter'),'Artifact':obj(m).get('artifact'),'Threshold':obj(m).get('threshold')} for m in seq(obj(obj(profile).get('stage2')).get('methods'))])
        except (OSError,ValueError,yaml.YAMLError):
            st.info('Default profile unavailable.')
    st.caption(f'{len(reports)} supported local reports • Reports are snapshots, not verified current runtime results.')
    sections=['Evaluation and models','Query optimization','Release comparisons','Dataset provenance','Diagnostics','Experiment history']
    section=st.radio('Research section',sections,horizontal=True,key='research_section')
    groups={'Evaluation and models':['Open-set evaluation','Panel evaluation','Historical evaluation','Stage 1 historical study','Legacy RF export'],
            'Query optimization':['Query selection','Panel evaluation'],'Release comparisons':['Release comparison','Threshold evaluation'],
            'Dataset provenance':['Dataset audit','Reference overlap'],'Diagnostics':['Harness validation','Offline diagnostics'],
            'Experiment history':list({r.kind for r in reports})}
    matching=[r for r in reports if r.kind in groups[section]]
    if section=='Experiment history':
        table([{'Report':r.source,'Type':r.kind,'Artifact':r.data.get('artifact_id'),'Dataset':r.data.get('dataset_id'),'Partition':r.data.get('partition'),'Status':r.data.get('status'),'Recorded time':r.data.get('created_at',r.data.get('created_utc',r.data.get('started_at')))} for r in matching])
    if section=='Evaluation and models': matching.sort(key=lambda r:(r.kind!='Panel evaluation',r.source))
    if section=='Query optimization': matching.sort(key=lambda r:(r.kind!='Query selection',r.source))
    if matching:
        options={r.source:r for r in matching}
        selected=st.selectbox('Stored report',list(options),key='research_report_'+section)
        r=options[selected]; d=r.data; key='research_'+section+'_'+selected
        st.caption('Source: system/reports/'+selected+' • '+r.kind)
        try:
            if r.kind=='Open-set evaluation':
                if d.get('status') == 'mock_plumbing_only' or d.get('judge_provider') == 'mock':
                    st.info('Mock only; no identification metrics.')
                else:
                    st.warning('Exploratory open-set replay; unseen is a rejection outcome, not an identified model.')
                    primary=obj(d.get('primary')); m=obj(d.get('test_metrics'))
                    def rate(n,k):
                        n,k=count(n),count(k)
                        return n/k if k and n is not None and n<=k else None
                    table([{'Measure':'Known exact match','Rate':rate(primary.get('known_correct'),primary.get('known_cases')),'Cases':primary.get('known_cases')},
                           {'Measure':'Known false rejection','Rate':rate(primary.get('known_false_rejections'),primary.get('known_cases')),'Cases':primary.get('known_cases')},
                           {'Measure':'Unseen recall','Rate':rate(primary.get('unseen_correct'),primary.get('unseen_cases')),'Cases':primary.get('unseen_cases')},
                           {'Measure':'Overall exact/pooled match','Rate':number(m.get('accuracy'),probability=True),'Cases':m.get('traces')}],('Rate',))
                    st.caption('Fixed probe replay; no independently certified holdout. Errors and ordinary abstentions are not unseen predictions.')
                    matrix_view(m,catalog,key)
            elif r.kind=='Panel evaluation': panel(d,catalog,key)
            elif r.kind=='Query selection': selection(d,key)
            elif r.kind=='Release comparison': release(d,catalog,key)
            elif r.kind=='Threshold evaluation':
                choice=selected_first_pass(d); m=choice['metrics']
                st.warning('Team-reported exploratory first-pass comparison selected after reviewing test performance. Not independently reproduced here; LoRA training overlap and incomplete unseen recognition remain limitations.')
                st.text('RF V3 (0.45) → Harness V3 (0.85) → LoRA V3.11 (0.65)')
                table([{'Measure':label,'Rate':m[k],'Cases':m[n]} for label,k,n in (
                    ('Known exact accuracy','known_accuracy','known_n'),('Unseen recall','unknown_detection_rate','unseen_n'),
                    ('Overall open-set accuracy','open_set_accuracy','n'),('Unseen false acceptance','unseen_false_acceptance_rate','unseen_n'))],('Rate',))
                st.caption('The report’s top-level selected policy is a different calibration-selected final gate. The values above are from the exact first-pass exploratory comparison, not that gate.')
            elif r.kind=='Dataset audit': audit(d)
            elif r.kind=='Reference overlap': overlap(d)
            elif r.kind=='Offline diagnostics':
                st.info('Stored offline replay, not a live accuracy measurement.'); diagnostic(d)
            else: historical(d,r.kind)
        except (TypeError, ValueError, KeyError, OverflowError, AttributeError):
            st.warning('Some report fields are incompatible; no missing metrics will be inferred.')
        with st.expander('Recorded provenance and limitations',expanded=True): metadata(d)
    else: st.info('No compatible reports for this section. Add trusted evaluation JSON under system/reports and refresh.')
    if section=='Diagnostics':
        st.subheader('Inspect an existing live job (optional)')
        st.caption('Explicit owner-authenticated localhost GET only. No new inference. Chat text, card payloads and raw judge diagnostics are not displayed or cached by this page.')
        job_id=st.text_input('Existing Stage 2 job ID',key='research_job_id')
        if st.button('Read existing job diagnostics',disabled=not bool(token and job_id),key='research_job_read'):
            try:
                job=DemoAPI().poll(job_id.strip(),token)
                st.write('Job status:',job['status']); elapsed=job_elapsed(job)
                if elapsed is not None: metric('Worker elapsed seconds (total)',round(elapsed,2))
                if job.get('error_code'): st.write('Error category:',job['error_code'])
                if job.get('result'): diagnostic(job['result'])
                else: st.info('No completed method evidence available yet.')
            except DemoAPIError as exc: st.error(str(exc))
        if not token: st.caption('Enter your local bearer token in the sidebar to inspect an existing job.')
    if issues:
        with st.expander('Unavailable or unsupported report files'):
            for issue in issues: st.text(issue)
