"""Local developer registry and explicitly reviewed identity registration."""
from pathlib import Path
import os
import json
import yaml
import streamlit as st
from system.fingerprinting.registry import ArtifactRegistry
from system.fingerprinting.onboarding import identities as identity
from system.fingerprinting.release import history
from system.backend.services.profiles import profile_rows
from .deployments import card_browser


def registry_rows(root,catalog):
    reg=ArtifactRegistry(root,catalog); artifacts=[]; models=[]
    for aid in reg.artifact_ids:
        try:
            m=reg.get(aid); opts=m.options
            artifacts.append({'Artifact':aid,'Stage':m.stage,'Adapter':m.adapter,'Model count':len(m.supported_models),
                              'Probe IDs':', '.join(opts.get('probe_ids',[])), 'Unseen policy':str(opts.get('unseen_policy','Not declared')),
                              'Manifest SHA256':m.manifest_sha256,'Models':list(m.supported_models)})
        except Exception:
            artifacts.append({'Artifact':aid,'Error':'Manifest invalid or unavailable','Models':[]})
    _,routes=identity.collector(Path(root)/'collector/models.yaml')
    for mid in sorted(catalog.model_ids):
        m=catalog.get(mid); r=routes.get(mid); support=[a['Artifact'] for a in artifacts if mid in a['Models'] and a.get('Stage')==2]
        models.append({'Model':mid,'Display name':m.display_name,'Family':m.family_id,'Provider':m.provider,'Route':m.provider_model_id,
                       'Collector': 'Missing' if not r else 'Enabled' if r.get('enabled',True) else 'Disabled',
                       'Card files':sum((Path(root).parent/'cards/data'/d/(mid+'.yaml')).is_file() for d in identity.DOMAINS),
                       'Declared Stage 2 support':', '.join(support) or 'None — not individually supported'})
    return models,artifacts


def dataset_rows(root):
    out=[]
    for p in sorted((Path(root)/'datasets/collector_raw').glob('*/manifest.json')):
        try:
            d=json.loads(p.read_text(encoding='utf-8'))
            out.append({'Dataset':p.parent.name,'Usage':str(d.get('usage','Not declared')),'Summary':json.dumps(d.get('summary',d.get('totals',{}))),
                        'Splits':', '.join(x.parent.name for x in sorted((p.parent/'splits').glob('*/split_manifest.json')))})
        except (ValueError,OSError): out.append({'Dataset':p.parent.name,'Error':'Manifest unavailable'})
    return out


def show_registry(root,catalog,label):
    st.header('Model and artifact registry')
    st.caption('Local repository metadata. Declared support is not validated accuracy, publication or active use. Profile selection is in Settings.')
    tab=st.radio('Registry section',['Models and families','Classifier artifacts','Datasets','Profiles and releases','Add new model'],horizontal=True,key='registry_tab')
    if tab=='Add new model':
        add_model(root); return
    if tab=='Models and families':
        models,_=registry_rows(root,catalog)
        st.dataframe(models,hide_index=True,use_container_width=True)
        st.dataframe([{'Family':f,'Members':sum(m['Family']==f for m in models)} for f in sorted({m['Family'] for m in models})],hide_index=True)
        st.caption('Card counts are file presence only. Run the structural audit for validation.')
        if st.button('Run structural card and collector audit'):
            try: st.json(identity.status(root),expanded=False)
            except Exception: st.error('Audit failed; run onboard-model status from the CLI for details.')
        card_browser(catalog,label,key='registry_card')
    elif tab=='Classifier artifacts':
        _,artifacts=registry_rows(root,catalog); st.dataframe([{k:v for k,v in a.items() if k!='Models'} for a in artifacts],hide_index=True,use_container_width=True)
        aid=st.selectbox('Inspect registered artifact',[a['Artifact'] for a in artifacts],key='registry_artifact')
        if aid:
            a=next(x for x in artifacts if x['Artifact']==aid); st.write('Declared supported identities'); st.write(a['Models'])
            if st.button('Verify required files and checksums'):
                try:
                    from dataclasses import asdict
                    st.json(asdict(ArtifactRegistry(root,catalog).readiness(aid)))
                except Exception: st.error('Artifact verification failed.')
    elif tab=='Datasets':
        st.dataframe(dataset_rows(root),hide_index=True,use_container_width=True)
        st.caption('Manifest inventory only; use the existing dataset audit CLI to verify hashes and partitions.')
    else:
        st.dataframe(profile_rows(),hide_index=True,use_container_width=True)
        st.caption('Sequential is the only live-chat profile. The three standalone profiles are available to authenticated API clients. Listing a profile does not indicate worker readiness.')
        try:
            receipts=history(root)
            if receipts: st.json(receipts,expanded=False)
            else: st.info('No local release receipts recorded.')
        except Exception: st.warning('Release receipts could not be read.')


def add_model(root):
    st.subheader('Register a target model')
    st.info('Registration adds catalog metadata and a disabled collector route. It does not train an identifier, add a model card automatically, or make the model individually recognizable. Use an existing provider transport.')
    with st.form('new_model_spec'):
        s={}
        for field,label in [('model_id','Canonical model ID (lowercase)'),('display_name','Display name'),('family_id','Canonical family ID'),('family_name','Family display name'),('developer','Developer')]:
            s[field]=st.text_input(label)
        s['provider']=st.selectbox('Provider',identity.PROVIDERS)
        s['provider_model_id']=st.text_input('Exact provider routing ID')
        s['access']=st.selectbox('Access',['open','closed'])
        s['identity_source']=st.text_input('HTTPS identity documentation URL (not fetched)')
        s['researched_by']=st.text_input('Researcher responsible')
        allow=st.checkbox('Allow a new family if needed')
        preview=st.form_submit_button('Validate and preview')
    if preview:
        st.session_state.pop('registry_preview',None)
        st.session_state.pop('registry_confirm',None)
        try:
            s=identity.validate_spec({k:v.strip() for k,v in s.items()}); result=identity.plan(root,s,allow)
            st.session_state['registry_preview']=(s,allow,result)
        except (ValueError,OSError) as exc: st.error(str(exc))
        except Exception: st.error('Could not validate registration. Check local catalog and collector files.')
    data=st.session_state.get('registry_preview')
    if data:
        spec,allow,result=data
        st.write('Validated submission (review these exact values)'); st.json(spec); st.json(result)
        st.download_button('Download onboarding specification',json.dumps(spec,indent=2),file_name=spec['model_id']+'.json',mime='application/json')
        # Separate, single-model collection config: downloading does not enable the shared collector.
        collection={'models':[{'model_key':spec['model_id'],'provider':spec['provider'],'model_id':spec['provider_model_id'],'enabled':True}]}
        st.download_button('Download single-model collection configuration',yaml.safe_dump(collection,sort_keys=False),file_name=spec['model_id']+'-collection.yaml',mime='text/yaml')
        st.caption('After registration, put the collection YAML in system/collector. Dry-run the collector first; actual collection is separately authorized and may incur costs. Keep a fresh output directory and a reviewed collection protocol.')
        st.code('python system/collector/collect.py --models system/collector/'+spec['model_id']+'-collection.yaml --model '+spec['model_id']+' --prompts system/collector/prompts/fingerprinting_prompts.yaml --prompt-set-version fingerprint_v0 --persona P13 --samples 1 --dry-run',language='powershell')
        if os.environ.get('SYSTEM_ENABLE_LOCAL_MODEL_ONBOARDING')!='1':
            st.caption('Registration is disabled by default. Enable the local developer write flag, or use the existing onboarding CLI with the downloaded spec.'); return
        acknowledge=st.checkbox('I reviewed this exact submission and authorize changes to the shared local catalog and collector configuration',key='registry_confirm')
        if st.button('Register reviewed model',disabled=not acknowledge,type='primary'):
            try:
                current=identity.plan(root,spec,allow)
                if current!=result: raise ValueError('Registry changed since preview; validate again.')
                registered=identity.register(root,spec,allow); st.session_state.pop('registry_preview',None)
                st.success('Registered. Restart the API, worker and frontend before using the new catalog identity.'); st.json(registered)
                st.caption('Next: collect approved probe data, register a new dataset, train/rebuild candidate artifacts, evaluate and review publication. No automatic collection or activation.')
            except (ValueError,OSError) as exc: st.error(str(exc))
            except Exception: st.error('Registration failed; inspect the repository before retrying.')
