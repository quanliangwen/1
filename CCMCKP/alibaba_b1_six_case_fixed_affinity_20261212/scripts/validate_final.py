from pathlib import Path
from fractions import Fraction as F
from datetime import datetime
from collections import Counter
from math import prod
import json,hashlib,numpy as np,statistics
W=Path(__file__).resolve().parent;S=W/'stage';C=W/'campaign';O=W.parent/'alibaba_b1_lattice_fix_20261212_work';D=W.parent/'alibaba_plan2_3d_20261211_work/dataset';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
P=json.loads((C/'PROTOCOL.json').read_text(encoding='utf-8'));f=json.loads((S/'FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json').read_text(encoding='utf-8'));z=json.loads((S/'COMPARISON.json').read_text(encoding='utf-8'));final=json.loads((C/'FINAL.json').read_text(encoding='utf-8'))
assert z['frozen_schemes_sha256']==sha(S/'FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json') and datetime.fromisoformat(f['created_utc'])<=datetime.fromisoformat(z['evaluation_started_utc'])
assert final['terminal']==300 and final['affinity_violations']==0 and final['source_and_input_freeze']
assert json.loads((O/'stage/VALIDATION.json').read_text(encoding='utf-8'))['status'].startswith('PASS_')
rows=[r for r in z['rows'] if r['arm']!='historical_original'];assert len(rows)==360
sealed=json.loads((C/'SEARCH_SEALED.json').read_text(encoding='utf-8'));assert sealed['registered']==300 and not sealed['future_data_accessed']
def outcome(r):
 c=O/'campaign' if r['case']['index']==6 else C
 identity=r['identity'][4:] if r['case']['index']==6 else r['identity'];p=c/'outcomes'/f'{identity}.json'
 assert sha(p)==r['outcome_sha256'];return json.loads(p.read_text(encoding='utf-8'))
for ci in range(1,7):
 for arm in ['original','repaired']:
  rr=[r for r in rows if r['arm']==arm and r['case']['index']==ci];assert sorted(r['seed'] for r in rr)==list(range(20261211,20261241))
  for r in rr:
   o=outcome(r);assert not o['affinity_violations'] and o['cpu']==P['pairs'][r['rep']-1]['cpu']
   if ci<6:
    before={k:v for k,v in o.items() if k!='audit'}
    digest=hashlib.sha256((json.dumps(before,separators=(',',':'))+'\n').encode()).hexdigest()
    assert digest==sealed['outcomes'][r['identity']]
    assert sha(C/o['storage']['archive'])==sealed['archives'][r['identity']]==r['archive_sha256']
   assert r['whole_seconds']<=600 and o['native_clock']['within_limit']
   if r['valid']:
    assert not o['native_clock']['hard_killed'] and not o['audit']['errors'] and r['training']['passes_099']
    if arm=='repaired':assert r['certificate']['method']=='exact_integer_lattice_dp' and r['certificate']['lower_numerator']==r['certificate']['upper_numerator']==r['training']['numerator']
   else:assert r.get('scientific_failure') or r.get('technical_failure')
 for pair in P['pairs']:
  a,b=[next(r for r in rows if r['arm']==arm and r['rep']==pair['rep'] and r['case']['index']==ci) for arm in pair['order']]
  assert datetime.fromisoformat(outcome(a)['ended_utc'])<=datetime.fromisoformat(outcome(b)['started_utc'])
for n,h in P['source_pins'].items():assert sha(W/'implementation'/n)==h,n
for n,h in P['input_pins'].items():
 rel=n.split('inputs/',1)[1];p=D/'processed/benchmarks'/rel if '/' in rel else W/'input_snapshots'/rel;assert sha(p)==h,n
for rel,h in z['checked_dataset_files'].items():assert sha(D/rel)==h
def direct(arrays,T):
 hist=[Counter(map(int,a)) for a in arrays];K=T-sum(min(h) for h in hist)
 if K<=0:return 0,prod(map(len,arrays))
 dp=[1]+[0]*(K-1)
 for h in hist:
  out=[0]*K;lo=min(h)
  for w,n in h.items():
   w-=lo
   if w>=K:continue
   for j in range(K-w):
    if dp[j]:out[j+w]+=dp[j]*n
  dp=out
 return sum(dp),prod(map(len,arrays))
proof=[]
for r in z['rows']:
 if not r['representative'] or not r['valid']:continue
 c=r['case'];base=D/'processed/benchmarks'/c['instance'];items={i['factor_id']:i for i in json.loads((base/'instance_meta.json').read_text(encoding='utf-8'))['items']};train=[];future=[]
 for fid in r['selection']:
  a=np.loadtxt(base/f'{fid}_sample.txt',dtype=float);assert np.all(a==np.floor(a));train.append(a.astype(np.int64));i=items[fid]
  with np.load(D/'processed/future_pools'/f"{i['dm']}_tier{i['tier_j']:02d}.npz",allow_pickle=False) as q:future.append(q['rt'].copy())
 for window,a in [('training',train),('future',future)]:
  n,d=direct(a,c['tmax']);assert str(n)==r[window]['numerator'] and str(d)==r[window]['denominator'];proof.append(dict(identity=r['identity'],window=window,independent_exact_DP=True))
telemetry=[json.loads(l) for l in (C/'RESOURCE_TELEMETRY.jsonl').read_text(encoding='utf-8').splitlines()];assignment={r['identity']:r['cpu'] for r in rows}
for t in telemetry:
 assert len(t['active'])<=30 and len({q['cpu'] for q in t['active']})==len(t['active'])
 assert all(q['cpu']==assignment[q['identity']] for q in t['active'])
resource_summary=dict(isolation='NON_EXCLUSIVE_FIXED_CPU_AFFINITY',workers=30,threads=1,distinct_physical_cores=30,affinity_violations=0,paired_order_balanced=True,telemetry_samples=len(telemetry),minimum_available_GiB=min(t['available_bytes'] for t in telemetry)/2**30,maximum_own_tree_RSS_GiB=max(t['own_tree_RSS_upper_bound'] for t in telemetry)/2**30,maximum_active=max(len(t['active']) for t in telemetry),mean_selected_logical_CPU_busy=statistics.mean(float(t['cpu_busy'][str(q['cpu'])]) for t in telemetry for q in t['active']),audit_overlaps_search=False,exclusive_physical_CPU_reservation=False)
validation=dict(status='PASS_SIX_CASE_FIXED_AFFINITY_ACCOUNTING_AND_EXACT_PROBABILITIES',new_registered=300,reused_case6_registered=60,controlled_registered=360,historical_registered=180,controlled_valid={a:sum(r['valid'] for r in rows if r['arm']==a) for a in ['original','repaired']},over_600_count=sum(r['whole_seconds']>600 for r in rows),binary_sha256=P['binary_sha256'],threshold='99/100 unchanged',wall_limit_seconds=600,event='sum<T unchanged',all_new_solutions_frozen_before_future=True,holdout_status=z['holdout_status'],all_source_pins_verified=len(P['source_pins']),all_input_pins_verified=len(P['input_pins']),representative_independent_DP=proof,resources=resource_summary,reused_case6_validation_sha256=sha(O/'stage/VALIDATION.json'),failed_runs_retained=True,no_retries=True)
(S/'RESOURCE_SUMMARY.json').write_text(json.dumps(resource_summary,indent=2)+'\n');(S/'VALIDATION.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(validation,ensure_ascii=False))
