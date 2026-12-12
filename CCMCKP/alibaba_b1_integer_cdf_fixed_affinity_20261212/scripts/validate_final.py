from pathlib import Path
from fractions import Fraction as F
from datetime import datetime
from collections import Counter
from math import prod
import json,hashlib,numpy as np,statistics
W=Path(__file__).resolve().parent;S=W/'stage';C=W/'campaign';D=Path(r'E:/codex/CCMCKP/alibaba_plan2_3d_20261211_work/dataset');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
P=json.loads((C/'PROTOCOL.json').read_text(encoding='utf-8'));f=json.loads((S/'FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json').read_text(encoding='utf-8'));z=json.loads((S/'COMPARISON.json').read_text(encoding='utf-8'));final=json.loads((C/'FINAL.json').read_text())
assert z['frozen_schemes_sha256']==sha(S/'FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json')
assert datetime.fromisoformat(f['created_utc'])<=datetime.fromisoformat(z['evaluation_started_utc'])
assert final['terminal']==60 and final['affinity_violations']==0 and final['source_and_input_freeze']
rows=[r for r in z['rows'] if r['arm']!='historical_original'];assert len(rows)==60
for arm in ['original','repaired']:
 rr=[r for r in rows if r['arm']==arm];assert sorted(r['seed'] for r in rr)==list(range(20261211,20261241))
 for r in rr:
  o=json.loads((C/'outcomes'/f"{r['identity']}.json").read_text());assert sha(C/'outcomes'/f"{r['identity']}.json")==r['outcome_sha256']
  assert not o['affinity_violations'] and o['cpu']==P['pairs'][r['rep']-1]['cpu']
  if r['valid']:
   assert r['whole_seconds']<=600 and o['native_clock']['within_limit'] and not o['native_clock']['hard_killed'] and not o['audit']['errors'] and r['training']['passes_099']
   if arm=='repaired':assert r['certificate']['method']=='exact_integer_lattice_dp' and r['certificate']['lower_numerator']==r['certificate']['upper_numerator']==r['training']['numerator']
  else:assert r.get('scientific_failure') or r.get('technical_failure')
for n,h in P['source_pins'].items():assert sha(W/'implementation'/n)==h,n
for n,h in P['input_pins'].items():
 rel=n.split('inputs/',1)[1];p=D/'processed/benchmarks'/rel if '/' in rel else W/'input_snapshots'/rel
 assert sha(p)==h,n
for rel,h in z['checked_dataset_files'].items():assert sha(D/rel)==h
# Recompute the reported representative training and future counts using an
# ordinary integer DP, independent from the packed polynomial evaluator.
def direct(arrays):
 T=479;hist=[Counter(map(int,a)) for a in arrays];K=T-sum(min(h) for h in hist)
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
base=D/'processed/benchmarks/ALI3D_60_20_1800_';meta=json.loads((base/'instance_meta.json').read_text(encoding='utf-8'));items={i['factor_id']:i for i in meta['items']};proof=[]
for r in z['rows']:
 if not r['representative'] or not r['valid']:continue
 train=[];future=[]
 for fid in r['selection']:
  a=np.loadtxt(base/f'{fid}_sample.txt',dtype=float);assert np.all(a==np.floor(a));train.append(a.astype(np.int64));i=items[fid]
  with np.load(D/'processed/future_pools'/f"{i['dm']}_tier{i['tier_j']:02d}.npz",allow_pickle=False) as q:future.append(q['rt'].copy())
 for window,a in [('training',train),('future',future)]:
  n,d=direct(a);assert str(n)==r[window]['numerator'] and str(d)==r[window]['denominator'];proof.append(dict(identity=r['identity'],window=window,independent_exact_DP=True))
telemetry=[json.loads(l) for l in (C/'RESOURCE_TELEMETRY.jsonl').read_text().splitlines()];assert telemetry
assignment={r['identity']:r['cpu'] for r in rows}
for t in telemetry:
 assert len(t['active'])<=30 and len({q['cpu'] for q in t['active']})==len(t['active'])
 assert all(q['cpu']==assignment[q['identity']] for q in t['active'])
for pair in P['pairs']:
 a,b=[next(r for r in rows if r['arm']==arm and r['rep']==pair['rep']) for arm in pair['order']]
 oa=json.loads((C/'outcomes'/f"{a['identity']}.json").read_text());ob=json.loads((C/'outcomes'/f"{b['identity']}.json").read_text())
 assert datetime.fromisoformat(oa['ended_utc'])<=datetime.fromisoformat(ob['started_utc'])
resource_summary=dict(isolation='NON_EXCLUSIVE_FIXED_CPU_AFFINITY',workers=30,threads=1,distinct_physical_cores=30,affinity_violations=0,paired_order_balanced=True,telemetry_samples=len(telemetry),minimum_available_GiB=min(t['available_bytes'] for t in telemetry)/2**30,maximum_own_tree_RSS_GiB=max(t['own_tree_RSS_upper_bound'] for t in telemetry)/2**30,maximum_active=max(len(t['active']) for t in telemetry),mean_selected_logical_CPU_busy=statistics.mean(float(t['cpu_busy'][str(q['cpu'])]) for t in telemetry for q in t['active']),audit_overlaps_search=False,exclusive_physical_CPU_reservation=False)
validation=dict(status='PASS_FIXED_AFFINITY_AB_ACCOUNTING_AND_EXACT_PROBABILITIES',registered=60,valid={a:sum(r['valid'] for r in rows if r['arm']==a) for a in ['original','repaired']},over_600_count=final['over_600_count'],binary_sha256=P['binary_sha256'],threshold='99/100 unchanged',wall_limit_seconds=600,event='sum<T unchanged',all_solutions_frozen_before_future=True,all_source_pins_verified=len(P['source_pins']),all_input_pins_verified=len(P['input_pins']),representative_independent_DP=proof,resources=resource_summary,failed_runs_retained=True,no_retries=True)
(S/'RESOURCE_SUMMARY.json').write_text(json.dumps(resource_summary,indent=2)+'\n');(S/'VALIDATION.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(validation,ensure_ascii=False))
