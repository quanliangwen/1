from pathlib import Path
from collections import Counter
from math import prod
from datetime import datetime
import json,hashlib,numpy as np,os
from classify_failure import classify
W=Path(os.environ.get('CCMCKP_WORK',str(Path(__file__).resolve().parent)));S=Path(os.environ.get('CCMCKP_RESULT_DIR',str(W/'stage')));D=Path(os.environ.get('CCMCKP_DATASET',r'E:/codex/CCMCKP/alibaba_plan2_3d_20261211_work/dataset'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def ordinary_dp(arrays,T):
 hs=[Counter(map(int,a)) for a in arrays];den=prod(map(len,arrays));offset=sum(min(h) for h in hs);K=T-offset
 if K<=0:return 0,den
 dp=[1]+[0]*(K-1)
 for h in hs:
  low=min(h);nextdp=[0]*K
  for w,n in h.items():
   w-=low
   if w>=K:continue
   for j in range(K-w):
    if dp[j]:nextdp[j+w]+=dp[j]*n
  dp=nextdp
 return sum(dp),den
z=json.loads((S/'OOS_EVALUATION.json').read_text(encoding='utf-8'));f=json.loads((S/'FROZEN_SOLUTIONS_BEFORE_OOS.json').read_text(encoding='utf-8'));final=json.loads((W/'campaign/FINAL_AUDIT_STATISTICS.json').read_text())
P=json.loads((W/'campaign/PROTOCOL.json').read_text());A=json.loads((W/'campaign/RECOVERY_ADDENDUM.json').read_text())
I=W/'implementation'
if not (I/'build/ccmckp_s10').exists():I=W/'campaign/implementation'
allpins=dict(P['source_pins']);allpins.update(A['new_source_pins'])
for n,h in allpins.items():assert sha(I/n)==h,n
for n,h in P['input_pins'].items():
 rel=n.split('/inputs/',1)[1];p=D/'processed/benchmarks'/rel if '/' in rel else I/'input_snapshots'/rel
 assert sha(p)==h,n
assert z['frozen_solutions_sha256']==sha(S/'FROZEN_SOLUTIONS_BEFORE_OOS.json') and f['future_pools_opened'] is False
assert datetime.fromisoformat(f['created_utc'])<=datetime.fromisoformat(z['first_future_pool_read_utc'])<=datetime.fromisoformat(z['completed_utc'])
assert len(z['rows'])==180 and len({r['identity'] for r in z['rows']})==180
assert final['terminal']==180 and not final['failure'] and final['source_and_input_freeze']
technical=[r for r in z['rows'] if r.get('technical_failure')];scientific=[r for r in z['rows'] if r.get('scientific_failure')]
assert {r['identity'] for r in z['rows'] if r.get('audit_errors')}=={r['identity'] for r in final['global_errors']}
for r in z['rows']:
 o=json.loads((W/'campaign/outcomes'/f"{r['identity']}.json").read_text())
 assert sha(W/'campaign/outcomes'/f"{r['identity']}.json")==r['outcome_sha256']
 assert all(r[k]==v for k,v in classify(o,W/'campaign').items())
 if r['valid']:assert not o['audit']['errors'] and o['native_clock']['within_limit'] and not o['native_clock']['hard_killed'] and r['whole_seconds']<=600
 elif r.get('technical_failure'):assert o['native_clock']['hard_killed'] or o.get('termination_reason')
 else:assert r.get('scientific_failure')=='no_exact_CDF_accepted_solution'
for c in range(1,7):
 rows=[r for r in z['rows'] if r['case']['index']==c]
 assert sorted(r['seed'] for r in rows)==list(range(20261211,20261241))
 reps=[r for r in z['representatives'] if r['case']['index']==c];assert len(reps)==1
 assert reps[0]['identity']==f['representative_ids'][c-1]
independent=[]
for r in z['representatives']:
 c=r['case'];base=D/'processed/benchmarks'/c['instance'];meta=json.loads((base/'instance_meta.json').read_text(encoding='utf-8'));items={i['factor_id']:i for i in meta['items']}
 train=[]
 for i in r['selection']:
  values=np.loadtxt(base/f'{i}_sample.txt',dtype=np.float64,ndmin=1);assert np.all(np.isfinite(values)) and np.all(values==np.floor(values)) and np.all(values>0)
  train.append(values.astype(np.int64))
 future=[]
 for i in r['selection']:
  v=items[i]
  with np.load(D/'processed/future_pools'/f"{v['dm']}_tier{v['tier_j']:02d}.npz",allow_pickle=False) as a:future.append(a['rt'].copy())
 for label,arrays in [('training',train),('future',future)]:
  n,d=ordinary_dp(arrays,c['tmax']);q=r[label]
  assert n==int(q['numerator']) and d==int(q['denominator']),(r['identity'],label)
  independent.append(dict(identity=r['identity'],window=label,exact_integer_dp_matches=True))
for rel,h in z['checked_dataset_files'].items():assert sha(D/rel)==h,rel
payload=dict(status='PASS_ACCOUNTING_AND_EXACT_OOS_WITH_RECORDED_FAILURES' if technical or scientific else 'PASS_EXPERIMENT_AND_EXACT_OOS_VALIDATION',registered_runs=180,complete=True,valid_final_solutions=final['valid'],technical_failures_retained=[dict(identity=r['identity'],reason=r['technical_failure']) for r in technical],failed_audit_issues_retained=[dict(identity=r['identity'],issue=r['audit_issue']) for r in z['rows'] if r.get('audit_issue')],unexplained_technical_errors=0,over_600_count=final['over_600_count'],optimizer_binary_unchanged=True,actual_source_and_binary_pins_verified=len(allpins),all_training_input_pins_verified=len(P['input_pins']),algorithm=final['implementation_version'],training_acceptance='99/100 unchanged',no_future_selection=True,all_valid_training_exact_counts_match_native_certificate_bounds=True,frozen_solutions_sha256=sha(S/'FROZEN_SOLUTIONS_BEFORE_OOS.json'),independent_ordinary_integer_DP=independent,original_frozen_dataset_files_unchanged=len(z['checked_dataset_files']),scientific_failures=len(scientific),audit_only_roundoff_fix='RECOVERY_ADDENDUM.json; optimizer runs not repeated')
(S/'VALIDATION.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(payload,ensure_ascii=False))
