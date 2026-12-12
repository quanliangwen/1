"""Describe failed runs without promoting them, rerunning, or weakening the auditor."""
from pathlib import Path,PurePosixPath
import hashlib,json,tarfile

def classify(outcome,campaign):
 a=outcome['audit'];clock=outcome['native_clock']
 if a['valid']:
  assert not a['errors']
  return dict(scientific_failure=None,technical_failure=None,audit_issue=None)
 if not a['errors']:
  assert a.get('scientific_failure')=='no_exact_CDF_accepted_solution'
  return dict(scientific_failure=a['scientific_failure'],technical_failure=None,audit_issue=None)
 if clock['hard_killed'] or outcome.get('termination_reason'):
  return dict(scientific_failure=None,technical_failure=outcome.get('termination_reason') or clock['termination_reason'],audit_issue=None)
 # Preserve the failed audit. A normal rc=1 exit with no final solution is
 # still a no-certificate scientific failure; disclose a late timeout cleanup.
 trace=a.get('traceback','')
 assert 'fft_policy_reader.py' in trace and "c['start']<=c['finish']<=598.1" in trace,('unexplained_audit_error',outcome['identity'],a)
 assert outcome['rc']==1 and clock['within_limit'] and not clock['hard_killed'] and outcome['whole_seconds']<=600
 info=outcome['storage'];name=PurePosixPath(info['archive']);assert not name.is_absolute() and '..' not in name.parts
 p=Path(campaign)/str(name);assert p.stat().st_size==info['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==info['sha256']
 with tarfile.open(p,'r:gz') as tf:
  assert 'RESULT.json' not in tf.getnames();b=tf.extractfile('S10_search.json').read()
  assert hashlib.sha256(b).hexdigest()==outcome['output_files']['S10_search.json']['sha256'];raw=json.loads(b)
 m=raw['BE_RO_model'];assert raw['selected'] is None and not m['certified_pool'] and not any(q['state']=='accepted' for q in m['native_calls'])
 late=[q for q in m['native_calls'] if q['finish']>598.1];assert late
 assert all(q['hard_timeout'] and q['state']=='unknown' and 'certificate' not in q and q['finish']<clock['algorithm_complete_seconds'] for q in late)
 return dict(scientific_failure='no_exact_CDF_accepted_solution',technical_failure=None,audit_issue='CDF_timeout_cleanup_exceeded_original_598p1_reader_bound')
