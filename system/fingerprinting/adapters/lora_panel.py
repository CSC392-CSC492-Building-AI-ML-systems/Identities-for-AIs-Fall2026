"""Imported v311 probe-only experimental inference; no accepted identities.

The supplied checkpoint is a sequence classifier. Applying it independently to
probe responses and averaging probabilities is a new, unvalidated panel ABI.
The notebook confirms response-only strip/truncate preprocessing; the original base revision is still unknown.
"""
from __future__ import annotations
import hashlib
import json
import math
import sys
import re
from time import perf_counter
from .lora import LoRAIdentifier, LoRAConfigurationError
from .lora_preprocessing import prepare_response, LEGACY_POLICY
from ..schemas import ProbeIdentificationInput, ProbeQuestion, IdentificationResult

ABI = 'lora_independent_response_mean_v1'
RESERVED = {'claude-haiku-5.5','gemma3-1b','gpt-6-luna','gpt-6.1-terra','llama3.2-1b','qwen2.5-3b'}
# A single cached model per worker process; integrity is rechecked before reuse.
_CACHE = None


def verify_bundle(manifest):
    root = manifest.directory.resolve()
    required = {'adapter_model.safetensors','adapter_config.json','tokenizer.json',
                'tokenizer_config.json','chat_template.jinja','labels.json','rejection_config.json','probe_panel.json'}
    if not required <= {x.relative_path for x in manifest.required_files}:
        raise LoRAConfigurationError('Missing required v311 files')
    for entry in manifest.required_files:
        path=(root/entry.relative_path).resolve()
        if not path.is_relative_to(root) or not path.is_file() or not entry.sha256:
            raise LoRAConfigurationError('Missing or unsafe LoRA payload')
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=entry.sha256:
                raise LoRAConfigurationError('LoRA payload checksum mismatch')
    cfg=json.loads((root/'adapter_config.json').read_text(encoding='utf-8'))
    if (cfg.get('task_type')!='SEQ_CLS' or cfg.get('peft_type')!='LORA'
        or cfg.get('base_model_name_or_path')!='Qwen/Qwen2.5-1.5B' or cfg.get('r')!=32
        or cfg.get('lora_alpha')!=64 or 'score' not in cfg.get('modules_to_save',[])):
        raise LoRAConfigurationError('Unexpected v311 PEFT contract')
    from safetensors import safe_open
    with safe_open(root/'adapter_model.safetensors',framework='numpy',device='cpu') as f:
        keys=[k for k in f.keys() if k.endswith('score.weight')]
        if len(keys)!=1 or list(f.get_slice(keys[0]).get_shape())!=[10,1536]:
            raise LoRAConfigurationError('Missing ten-class trained score head')
    return keys[0]


class LoRAProbeIdentifier(LoRAIdentifier):
    evidence_policy='probe_only'

    def __init__(self,manifest,*,predictor=None):
        super().__init__(manifest,predictor=predictor)
        o=manifest.options; root=manifest.directory
        if (o.get('probe_abi')!=ABI or o.get('base_model')!='Qwen/Qwen2.5-1.5B'
            or o.get('label_order_status')!='confirmed' or self.acceptance_policy!='review_only'
            or self.input_policy!=LEGACY_POLICY or self.max_tokens!=512 or len(self.labels)!=10
            or set(self.labels)&RESERVED):
            raise LoRAConfigurationError('Invalid v311 probe policy')
        labels=json.loads((root/'labels.json').read_text(encoding='utf-8'))
        rej=json.loads((root/'rejection_config.json').read_text(encoding='utf-8'))
        policy=o.get('unseen_policy',{})
        if (labels!={label:i for i,label in enumerate(self.labels)} or any(type(v) is not int for v in labels.values())
            or set(rej.get('known_models',[]))!=set(self.labels) or set(rej.get('unseen_models',[]))!=RESERVED
            or rej.get('method')!='max_softmax_probability' or rej.get('max_tokens')!=self.max_tokens
            or rej.get('threshold')!=0.8 or policy.get('threshold')!=0.8
            or policy.get('mode')!='mean_softmax_experimental_v1'):
            raise LoRAConfigurationError('v311 label or rejection contract mismatch')
        self.unseen_threshold=0.8
        panel=json.loads((root/'probe_panel.json').read_text(encoding='utf-8'))
        self._probes=tuple(ProbeQuestion(q['id'],q['text']) for q in panel)
        ids=[q.probe_id for q in self._probes]
        if ids!=o.get('probe_ids') or len(ids)!=6 or len(set(ids))!=6 or 'UI-INITIAL' in ids:
            raise LoRAConfigurationError('Invalid v311 probe panel')

    def required_probes(self):return self._probes

    def _load_predictor(self):
        global _CACHE
        if not re.fullmatch('[0-9a-f]{40}',str(self.base_revision or '')):
            raise LoRAConfigurationError('Bind a local base model commit before v311 inference')
        verify_bundle(self.manifest)
        key=(str(self.manifest.directory.resolve()),self.manifest.manifest_sha256,self.base_revision)
        if _CACHE is not None and _CACHE[0]==key:return _CACHE[1]
        # Drop the previous model reference before allocating a replacement.
        _CACHE=None
        import torch
        from peft import PeftModel, get_peft_model_state_dict
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        from safetensors import safe_open
        root=self.manifest.directory
        tok=AutoTokenizer.from_pretrained(str(root),local_files_only=True,trust_remote_code=False)
        if tok.pad_token is None:tok.pad_token=tok.eos_token
        if tok.pad_token_id is None:raise LoRAConfigurationError('Missing padding token')
        tok.padding_side='right'
        print('LoRA V3.11: loading base model; an initial missing score.weight is expected before the trained adapter is loaded.', file=sys.stderr, flush=True)
        base=AutoModelForSequenceClassification.from_pretrained(self.manifest.options['base_model'],
            revision=self.base_revision,local_files_only=True,trust_remote_code=False,use_safetensors=True,
            num_labels=len(self.labels),id2label=dict(enumerate(self.labels)),label2id={v:i for i,v in enumerate(self.labels)})
        # Match the supplied notebook, which converts the base to float32.
        base=base.float()
        base.config.pad_token_id=tok.pad_token_id
        model=PeftModel.from_pretrained(base,str(root),is_trainable=False,local_files_only=True)
        # Check every supplied tensor was actually loaded, including the score
        # head, not merely that PEFT returned a model without raising.
        state=get_peft_model_state_dict(model)
        with safe_open(root/'adapter_model.safetensors',framework='pt',device='cpu') as f:
            for name in f.keys():
                loaded=state.get(name); saved=f.get_tensor(name)
                if (loaded is None or loaded.shape!=saved.shape or
                    not torch.equal(loaded.detach().cpu(),saved.to(loaded.dtype))):
                    raise LoRAConfigurationError('Loaded LoRA tensor differs from supplied weights')
        del state, saved, loaded
        print('LoRA V3.11: all saved adapter tensors verified, including the trained ten-class score.weight head.', file=sys.stderr, flush=True)
        device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        model.to(device);model.eval()
        def run(text):
            encoded=tok(prepare_response(text,self.input_policy),truncation=True,max_length=self.max_tokens,return_tensors='pt').to(device)
            if encoded['input_ids'].shape[-1]==0:raise LoRAConfigurationError('Empty token sequence')
            with torch.inference_mode():
                scores=torch.softmax(model(**encoded).logits.float(),dim=-1)[0]
            return scores.detach().cpu().tolist()
        _CACHE=(key,run)
        return run

    def preflight(self):
        if not self._loaded:
            self._predictor=self._load_predictor();self._loaded=True
        # Exercise actual local inference before a paid target request.
        self._scores('A local sequence-classification compatibility check.')

    def _scores(self,text):
        raw=list(self._predictor(text))
        if (len(raw)!=len(self.labels) or any(type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=1 for x in raw)
            or abs(sum(raw)-1)>1e-3):raise LoRAConfigurationError('Invalid LoRA probability vector')
        return raw

    def score_response(self,text):
        """Notebook-compatible individual nonblank response scoring (not live chat)."""
        text=prepare_response(text,self.input_policy)
        if not text:raise LoRAConfigurationError('Blank responses are excluded by the notebook')
        if not self._loaded:self._predictor=self._load_predictor();self._loaded=True
        return self._scores(text)

    def identify(self,context):
        start=perf_counter()
        if type(context) is not ProbeIdentificationInput:raise LoRAConfigurationError('LoRA v311 requires probe-only evidence')
        if set(context.probes)!={q.probe_id for q in self._probes}:raise LoRAConfigurationError('Incomplete or unexpected LoRA probes')
        answers=[]
        for q in self._probes:
            obs=context.probes[q.probe_id]
            if obs.prompt_id not in (None,q.probe_id) or obs.prompt_text!=q.prompt_text:raise LoRAConfigurationError('LoRA probe definition mismatch')
            if obs.response_text.strip():answers.append((q.probe_id,obs.response_text))
        diag={'artifact_id':self.artifact_id,'acceptance_policy':'review_only','unseen_threshold':self.unseen_threshold,'aggregation':ABI,'blank_probe_count':6-len(answers),'threshold_validated':False}
        if not answers:
            return IdentificationResult(method='lora',outcome='unknown',handoff_requested=True,reason='All completed probes were blank; abstention, not unseen',diagnostics=diag)
        if not self._loaded:self._predictor=self._load_predictor();self._loaded=True
        rows=[self.score_response(text) for _,text in answers]
        mean=[math.fsum(row[i] for row in rows)/len(rows) for i in range(len(self.labels))]
        ix=max(range(len(mean)),key=mean.__getitem__);maximum=mean[ix];unseen=maximum<self.unseen_threshold
        return IdentificationResult(method='lora',outcome='unknown',candidate_model_id=None if unseen else self.labels[ix],
            score=maximum,score_type='lora_mean_softmax',handoff_requested=True,model_scores=dict(zip(self.labels,mean)),
            probe_ids_used=[pid for pid,_ in answers],reason='Experimental unseen rejection' if unseen else 'Experimental probe candidate; review only',
            duration_ms=(perf_counter()-start)*1000,diagnostics={**diag,'unseen':unseen,'closed_set':False})
