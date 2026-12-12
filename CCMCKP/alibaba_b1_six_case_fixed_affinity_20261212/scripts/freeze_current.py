from pathlib import Path
from datetime import datetime,timezone
from fractions import Fraction as F
import json,hashlib,sys
W=Path(__file__).resolve().parent;C=W/'campaign';S=W/'stage';S.mkdir(exist_ok=True);D=Path(r'E:/codex/CCMCKP/alibaba_plan2_3d_20261211_work/dataset')
sys.path.insert(0,str(W/'readers'))
from record_reader import record_root
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
P=json.loads((C/'PROTOCOL.json').read_text(encoding='utf-8'));final=json.loads((C/'FINAL.json').read_text(encoding='utf-8'));assert final['terminal']==300 and final['affinity_violations']==0
for n,h in P['source_pins'].items():assert sha(W/'implementation'/n)==h,n
for n,h in P['input_pins'].items():
 rel=n.split('inputs/',1)[1];p=D/'processed/benchmarks'/rel if '/' in rel else W/'input_snapshots'/rel
 assert sha(p)==h,n
assert not (S/'FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json').exists()
rows=[];reps={}
for case in P['cases']:
 for arm in ['original','repaired']:
  for rep in range(1,31):
   identity=f'i{case["index"]:02d}_{arm}_r{rep:02d}';p=C/'outcomes'/f'{identity}.json';o=json.loads(p.read_text(encoding='utf-8'));a=o['audit'];assert o['seed']==20261210+rep and o['cpu']==P['pairs'][rep-1]['cpu'] and not o['affinity_violations']
   clock=o['native_clock'];root=record_root(C,o);raw=json.loads((root/'S10_search.json').read_text(encoding='utf-8'));m=raw['BE_RO_model']
   scientific=a.get('scientific_failure');technical=None;audit_issue=None
   if a['errors']:
    if clock['hard_killed'] or o.get('termination_reason'):technical=o.get('termination_reason') or clock['termination_reason']
    else:
     trace=a.get('traceback','');assert arm=='original' and 'fft_policy_reader.py' in trace and "c['start']<=c['finish']<=598.1" in trace,(identity,a)
     assert o['rc']==1 and not (root/'RESULT.json').exists() and raw['selected'] is None and not m['certified_pool'] and clock['within_limit']
     late=[q for q in m['native_calls'] if q['finish']>598.1];assert late and all(q['hard_timeout'] and q['state']=='unknown' for q in late)
     scientific='no_exact_CDF_accepted_solution';audit_issue='original_reader_CDF_cleanup_598p1_bound'
   assert a['valid'] or scientific or technical,(identity,a)
   r=dict(case=case,identity=identity,arm=arm,rep=rep,seed=o['seed'],cpu=o['cpu'],pair_order=P['pairs'][rep-1]['order'],valid=a['valid'],scientific_failure=scientific,technical_failure=technical,audit_issue=audit_issue,original_audit_errors=a['errors'],outcome_sha256=sha(p),archive_sha256=o['storage']['sha256'],whole_seconds=o['whole_seconds'],usage=o['usage'],native_clock=clock,first_returned_cost_seconds=a.get('first_returned_cost_seconds'),native_CDF_calls=len(m['native_calls']),native_CDF_elapsed=sum(q['elapsed'] for q in m['native_calls']),native_CDF_timeout_calls=sum(q['hard_timeout'] for q in m['native_calls']),native_CDF_states={s:sum(q['state']==s for q in m['native_calls']) for s in {q['state'] for q in m['native_calls']}})
   accepted_calls=[q for q in m['native_calls'] if q['state']=='accepted']
   r.update(first_feasibility_certificate_seconds=accepted_calls[0]['finish'] if accepted_calls else None,first_feasibility_cost=accepted_calls[0]['cost'] if accepted_calls else None,feasibility_first_calls=m.get('feasibility_first_calls',0),point_certificate_calls=sum(q.get('certificate',{}).get('method')=='exact_integer_lattice_dp' for q in m['native_calls']))
   if a['valid']:
    res=json.loads((root/'RESULT.json').read_text(encoding='utf-8'));selection=res['selection'];assert res['search_seed']==o['seed'] and res['algorithm_version']==P['versions'][arm] and selection==a['selection']
    assert clock['within_limit'] and not clock['hard_killed'] and r['whole_seconds']<=600
    costs=[float(v) for v in (D/'processed/benchmarks'/case['instance']/'cost.txt').read_text(encoding='utf-8').split()];ec=sum((F(costs[i]) for i in selection),F());assert str(ec)==a['exact_cost']
    r.update(cost=res['cost'],cost_exact=str(ec),selection=selection,certificate=res['certificate'])
   rows.append(r)
  good=[r for r in rows if r['arm']==arm and r['case']['index']==case['index'] and r['valid']]
  reps[str(case['index'])+'_'+arm]=min(good,key=lambda r:(F(r['cost_exact']),r['rep'],r['selection']))['identity'] if good else None
payload=dict(schema='B1_fixed_affinity_AB_schemes_before_future_v1',created_utc=datetime.now(timezone.utc).isoformat(),future_data_accessed=False,policy=P['representative_policy'],protocol_sha256=sha(C/'PROTOCOL.json'),registered=300,representatives=reps,rows=rows,dataset_registry_sha256=sha(D/'SHA256SUMS.json'),binary_sha256=P['binary_sha256'],resource_scope=P['resource_scope'])
(S/'FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print('FROZEN',len(rows),reps,sha(S/'FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json'))
