"""Read-only projections of local research reports. No model loading or network.

Recognize report contracts by shape, not file name; do not expose raw case rows,
conversation text, credentials, or arbitrary JSON. Reports are historical evidence,
not a publication/integrity gate. Only trusted team-generated reports belong here.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
import json
import math
from pathlib import Path

MAX_BYTES = 20 * 1024 * 1024
MAX_REPORTS = 500


@dataclass(frozen=True)
class Report:
    source: str
    kind: str
    data: dict


def number(value, *, probability=False):
    try:
        if type(value) not in (float, int) or not math.isfinite(value):
            return None
    except OverflowError:
        return None
    if probability and not 0 <= value <= 1:
        return None
    return value


def count(value):
    n = number(value)
    return int(n) if n is not None and n >= 0 and int(n) == n else None


def percent(value):
    n = number(value, probability=True)
    return 'Unavailable' if n is None else f'{100*n:.2f}%'


def obj(value):
    return value if isinstance(value, dict) else {}


def seq(value):
    return value if isinstance(value, list) else []


def identify_kind(d):
    if not isinstance(d, dict):
        return None
    if isinstance(d.get('test_identities'),dict) and isinstance(d.get('exploratory_comparisons'),list) and isinstance(d.get('selected'),dict):
        return 'Threshold evaluation'
    if d.get('schema') == 'stage2_release_evidence_v1':
        return 'Release comparison'
    if d.get('schema') == 'open_set_evaluation_v1':
        return 'Open-set evaluation'
    if 'test_metrics' in d and 'selected_panel' in d:
        return 'Panel evaluation'
    if d.get('algorithm') == 'greedy_forward_selection' and 'rounds' in d:
        return 'Query selection'
    if 'references' in d and 'split_id' in d:
        return 'Reference overlap'
    if 'records' in obj(d.get('summary')) and 'by_model' in obj(d.get('summary')):
        return 'Dataset audit'
    if d.get('mode') == 'offline_replay' and 'ui_result' in d:
        return 'Offline diagnostics'
    if 'judge_provider' in d and 'cases' in d and 'handoffs' in d:
        return 'Harness validation'
    if 'metrics' in d and ('scope' in d or 'artifact_id' in d):
        return 'Historical evaluation'
    if 'results' in d and 'n_pairs_per_approach' in d:
        return 'Stage 1 historical study'
    if 'heldout_accuracy' in d and 'test_rows' in d:
        return 'Legacy RF export'
    if 'run_id' in d and 'methods' in d and 'dataset_id' in d:
        return 'Training run'
    if 'report_files' in d and 'requested' in d:
        return 'Experiment summary'
    return None


def discover_reports(root: Path):
    """Return recognized reports and nonfatal source-level issues, deterministically."""
    root = root.resolve()
    reports, issues = [], []
    if not root.is_dir():
        return reports, ['Report directory unavailable.']
    files = sorted(root.rglob('*.json'))
    if len(files) > MAX_REPORTS:
        issues.append(f'Only the first {MAX_REPORTS} JSON files are considered.')
    for path in files[:MAX_REPORTS]:
        source = path.relative_to(root).as_posix()
        try:
            if path.is_symlink() or not path.resolve().is_relative_to(root) or any(p.is_symlink() for p in path.parents if p != root and p.is_relative_to(root)):
                raise ValueError('Unsafe report path')
            if path.stat().st_size > MAX_BYTES:
                raise ValueError('Report exceeds size limit')
            data = json.loads(path.read_text(encoding='utf-8'), parse_constant=lambda _: None)
            kind = identify_kind(data)
            if kind:
                reports.append(Report(source, kind, data))
            else:
                issues.append(f'{source}: unsupported report format (not displayed).')
        except (OSError, ValueError, UnicodeError, RecursionError):
            issues.append(f'{source}: unreadable, malformed or unsafe report (not displayed).')
    return reports, issues


def matrix_data(metrics):
    """Validate orientation and counts. Never guess missing labels or reshape."""
    labels = seq(metrics.get('labels', metrics.get('confusion_labels')))
    matrix = seq(metrics.get('confusion_matrix'))
    if not labels or len(labels) > 200 or not all(isinstance(x, str) and x for x in labels) or len(set(labels)) != len(labels):
        return None
    if len(matrix) != len(labels) or any(not isinstance(row,list) or len(row) != len(labels) or any(count(v) is None for v in row) for row in matrix):
        return None
    return labels, [[count(v) for v in row] for row in matrix]


def model_rows(metrics):
    valid = matrix_data(metrics)
    if not valid:
        return []
    labels, matrix = valid
    rows = []
    for i, label in enumerate(labels):
        if label == '__no_prediction__' or sum(matrix[i]) == 0:
            continue  # no actual-model support; remains visible in matrix
        support = sum(matrix[i]); predicted = sum(row[i] for row in matrix); correct = matrix[i][i]
        precision = correct / predicted if predicted else None
        recall = correct / support if support else None
        f1 = 2 * correct / (support + predicted) if support + predicted else None
        rows.append({'Model':label, 'Cases':support, 'Correct':correct, 'Precision':precision, 'Recall':recall, 'F1':f1})
    return rows


def family_rows(metrics, family_of):
    valid = matrix_data(metrics)
    if not valid:
        return []
    labels, matrix = valid
    families = [family_of.get(label) for label in labels]
    if any(not f and label != '__no_prediction__' for label,f in zip(labels,families)):
        return []  # Do not invent mappings for historical identities.
    rows = []
    for family in sorted({f for f in families if f}):
        indices = [i for i,f in enumerate(families) if f == family]
        total = sum(sum(matrix[i]) for i in indices)
        correct = sum(matrix[i][j] for i in indices for j in indices)
        if not total:
            continue
        rows.append({'Family':family,'Cases':total,'Correct family':correct,'Family recall':correct/total if total else None})
    return rows


def budget_rows(data):
    rows = []
    for item in seq(data.get('frozen_prefix_comparison')):
        item = obj(item)
        budget = count(item.get('budget'))
        if not budget:
            continue
        rows.append({'Probes':budget, 'Added probe':item.get('added_probe'), 'Selected':item.get('selected') is True,
                     'Validation accuracy':number(item.get('validation_accuracy'), probability=True),
                     'Test accuracy':number(item.get('test_accuracy'), probability=True),
                     'Test cases':count(item.get('test_traces'))})
    return sorted(rows,key=lambda r:r['Probes'])


def selection_rows(data):
    rows = []
    for round_ in seq(data.get('rounds')):
        round_ = obj(round_); selected = seq(round_.get('selected'))
        for candidate in seq(round_.get('candidates')):
            c = obj(candidate)
            rows.append({'Round':count(round_.get('budget')), 'Added probe':c.get('added_probe'),
                         'Panel':', '.join(str(p) for p in seq(c.get('panel'))),
                         'Selected':bool(selected and c.get('panel') == selected),
                         'Validation accuracy':number(c.get('accuracy'), probability=True),
                         'Macro F1':number(c.get('macro_f1'), probability=True)})
    return rows


def paired_rows(data, *, shared=False):
    """Only use comparisons that were generated together in a paired report."""
    if data.get('schema') != 'stage2_release_evidence_v1':
        return []
    cohort = obj(data.get('shared_label_comparison')) if shared else data
    rows=[]
    for role in ('candidate','baseline'):
        side=obj(cohort.get(role)); m=side if shared else obj(side.get('metrics'))
        if not m:
            continue
        rows.append({'Role':role, 'Artifact':obj(data.get(role)).get('artifact_id'), 'Cases':count(m.get('cases')),
                     'Correct':count(m.get('correct')), 'Candidate accuracy':number(m.get('accuracy'),probability=True),
                     'Macro F1':number(m.get('macro_f1'),probability=True), 'Coverage':number(m.get('candidate_coverage'),probability=True),
                     'Accepted':count(m.get('accepted')), 'Errors':count(m.get('errors')),
                     'Mean additional replay probes':number(m.get('mean_additional_replay_probes'))})
    return rows


def diagnostic_projection(result):
    """Project only method metadata, never chat text or raw judge payloads."""
    view = obj(result.get('ui_result')); evidence = obj(view.get('evidence'))
    rows=[]
    for item in seq(view.get('method_candidates')):
        m=obj(item)
        rows.append({'Method':m.get('method'), 'Artifact':m.get('artifact_id'), 'Status':m.get('status'),
                     'Candidate':m.get('candidate_model_id'), 'Raw score':number(m.get('score')),
                     'Score type':m.get('score_type'), 'Probes used':len(seq(m.get('probe_ids_used')))})
    return {'methods':rows,'provider':evidence.get('target_provider'),'judge':evidence.get('judge'),
            'agreement':view.get('candidate_agreement'),
            'additional_queries':len([p for p in seq(result.get('target_queries')) if p != 'UI-INITIAL'])}


def job_elapsed(job):
    try:
        start=datetime.fromisoformat(job['started_at']); end=datetime.fromisoformat(job['finished_at'])
        duration=(end-start).total_seconds()
        return duration if duration >= 0 else None
    except (KeyError, TypeError, ValueError):
        return None


def selected_first_pass(data):
    """Only the exact team-reported first-pass configuration (not final_gate)."""
    from system.fingerprinting.first_pass import ORDER, THRESHOLDS
    expected=dict(zip(ORDER, THRESHOLDS))
    matches=[c for c in seq(data.get('exploratory_comparisons')) if isinstance(c,dict)
             and c.get('policy')=='first_pass' and c.get('order')==list(ORDER) and c.get('thresholds')==expected]
    if len(matches)!=1: raise ValueError('Missing or ambiguous first-pass comparison')
    row=matches[0]; m=obj(row.get('metrics'))
    if not all(count(m.get(k)) is not None for k in ('n','known_n','unseen_n')) or m['known_n']+m['unseen_n']!=m['n']:
        raise ValueError('Invalid threshold report case counts')
    if any(number(m.get(k),probability=True) is None for k in ('known_accuracy','unknown_detection_rate','open_set_accuracy','unseen_false_acceptance_rate')):
        raise ValueError('Invalid threshold report metrics')
    return row
