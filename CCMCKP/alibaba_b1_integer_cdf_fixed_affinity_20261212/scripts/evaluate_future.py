from pathlib import Path
from fractions import Fraction as F
from datetime import datetime,timezone
from collections import Counter
import json,hashlib,csv,statistics,numpy as np
from exact_product import probability
W=Path(__file__).resolve().parent;S=W/'stage';D=Path(r'E:/codex/CCMCKP/alibaba_plan2_3d_20261211_work/dataset');OLD=Path(r'E:/codex/CCMCKP/alibaba_plan2_b1_oos_20261212_work')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
fp=S/'FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json';f=json.loads(fp.read_text(encoding='utf-8'));assert f['registered']==60 and not f['future_data_accessed'];assert not (S/'COMPARISON.json').exists()
pins=json.loads((D/'SHA256SUMS.json').read_text(encoding='utf-8'));assert sha(D/'SHA256SUMS.json')==f['dataset_registry_sha256'];checked={};traincache={};futurecache={};cache={};rows=[];opened=datetime.now(timezone.utc).isoformat()
def check(p):
 rel=p.relative_to(D).as_posix()
 if rel not in checked:
  h=sha(p);assert h==pins[rel]['sha256'] and p.stat().st_size==pins[rel]['bytes'];checked[rel]=h
base=D/'processed/benchmarks/ALI3D_60_20_1800_';check(base/'instance_meta.json');meta=json.loads((base/'instance_meta.json').read_text(encoding='utf-8'));items={i['factor_id']:i for i in meta['items']}
def arrays(s,window):
 result=[]
 for fid in s:
  if window=='train':
   if fid not in traincache:
    p=base/f'{fid}_sample.txt';check(p);values=[F(v) for v in p.read_text().split()];assert len(values)==1800 and all(v.denominator==1 and v>0 for v in values);traincache[fid]=np.array([v.numerator for v in values],dtype=np.int64)
   result.append(traincache[fid])
  else:
   i=items[fid];key=(i['dm'],i['tier_j'])
   if key not in futurecache:
    p=D/'processed/future_pools'/f'{key[0]}_tier{key[1]:02d}.npz';check(p)
    with np.load(p,allow_pickle=False) as z:
     assert np.all(z['timestamp']>=1260000) and np.all(z['timestamp']<1800000);futurecache[key]=z['rt'].copy()
   result.append(futurecache[key])
 return result
def evaluate(a):
 n,d=probability(a,479);return dict(numerator=str(n),denominator=str(d),probability=n/d,passes_099=n*100>=99*d)
for r in f['rows']:
 q=dict(r);q['representative']=r['identity']==f['representatives'][r['arm']]
 if r['valid']:
  key=tuple(r['selection'])
  if key not in cache:cache[key]=(evaluate(arrays(key,'train')),evaluate(arrays(key,'future')))
  train,future=cache[key];z=r['certificate'];n=int(train['numerator']);d=int(train['denominator']);assert int(z['lower_numerator'])*d<=n*int(z['denominator'])<=int(z['upper_numerator'])*d and train['passes_099']
  q.update(training=train,future=future,future_sample_min=min(map(len,arrays(key,'future'))),future_sample_max=max(map(len,arrays(key,'future'))))
 rows.append(q)
# Historical results are an explicitly separate reference, read after the new
# schemes have been frozen; they never initialize either program or select seeds.
hist=json.loads((OLD/'stage/OOS_EVALUATION.json').read_text(encoding='utf-8'));hr=[]
for r in hist['rows']:
 if r['case']['index']!=6:continue
 q=dict(r);q['arm']='historical_original';q['identity']='historical_'+r['identity'];q['cpu']=None;q['usage']=None;q['native_CDF_calls']=None;q['native_CDF_elapsed']=None;q['native_CDF_timeout_calls']=None;q['representative']=r['representative'];hr.append(q)
allrows=hr+rows;groups=[]
for arm in ['historical_original','original','repaired']:
 rr=[r for r in allrows if r['arm']==arm];gg=[r for r in rr if r['valid']];assert len(rr)==30
 def stat(key,func=statistics.mean):return func(key) if key else None
 costs=[r['cost'] for r in gg];tp=[r['training']['probability'] for r in gg];vp=[r['future']['probability'] for r in gg]
 rep=next((r['identity'] for r in rr if r['representative']),None)
 groups.append(dict(arm=arm,registered=30,valid=len(gg),failed=30-len(gg),representative=rep,cost_mean=stat(costs),cost_sd=statistics.stdev(costs) if len(costs)>1 else None,cost_min=stat(costs,min),training_probability_mean=stat(tp),training_probability_min=stat(tp,min),future_probability_mean=stat(vp),future_probability_min=stat(vp,min),future_pass_count=sum(r['future']['passes_099'] for r in gg),mean_seconds=statistics.mean(r['whole_seconds'] for r in rr),mean_CDF_seconds=statistics.mean(r['native_CDF_elapsed'] for r in rr) if arm!='historical_original' else None,CDF_timeout_calls=sum(r['native_CDF_timeout_calls'] for r in rr) if arm!='historical_original' else None,resource_scope='historical_mixed_shared_resources' if arm=='historical_original' else 'NON_EXCLUSIVE_FIXED_AFFINITY'))
pairs=[]
for rep in range(1,31):
 a=next(r for r in rows if r['arm']=='original' and r['rep']==rep);b=next(r for r in rows if r['arm']=='repaired' and r['rep']==rep)
 assert a['cpu']==b['cpu'] and a['seed']==b['seed']
 pairs.append(dict(rep=rep,seed=a['seed'],cpu=a['cpu'],order=a['pair_order'],original_valid=a['valid'],repaired_valid=b['valid'],original_cost=a.get('cost'),repaired_cost=b.get('cost'),cost_change=b['cost']-a['cost'] if a['valid'] and b['valid'] else None,original_seconds=a['whole_seconds'],repaired_seconds=b['whole_seconds'],original_future=a.get('future',{}).get('probability'),repaired_future=b.get('future',{}).get('probability')))
payload=dict(schema='B1_repair_fixed_affinity_AB_comparison_v1',frozen_schemes_sha256=sha(fp),evaluation_started_utc=opened,completed_utc=datetime.now(timezone.utc).isoformat(),scope='Same frozen 60x20x1800 loose case, T=479ms, strict sum<T, threshold99/100, total wall600s',probability_scope='Independent empirical marginal product, not production end-to-end SLA',cost_scope='frozen relative proxy, not USD',representative_policy=f['policy'],future_used_for_selection=False,unique_current_selections=len(cache),historical_source_sha256=sha(OLD/'stage/OOS_EVALUATION.json'),checked_dataset_files=checked,groups=groups,rows=allrows,paired_rows=pairs)
(S/'COMPARISON.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
fields=['identity','arm','rep','seed','cpu','valid','representative','cost','training_probability','future_probability','future_pass_099','whole_seconds','native_CDF_calls','native_CDF_elapsed','native_CDF_timeout_calls','cpu_user_seconds','cpu_system_seconds','scientific_failure','technical_failure','audit_issue']
with (S/'ALL_90_RUNS.csv').open('w',encoding='utf-8-sig',newline='') as out:
 w=csv.writer(out);w.writerow(fields)
 for r in allrows:w.writerow([r['identity'],r['arm'],r['rep'],r['seed'],r.get('cpu'),r['valid'],r['representative'],r.get('cost'),r.get('training',{}).get('probability'),r.get('future',{}).get('probability'),r.get('future',{}).get('passes_099'),r['whole_seconds'],r.get('native_CDF_calls'),r.get('native_CDF_elapsed'),r.get('native_CDF_timeout_calls'),(r.get('usage') or {}).get('user_seconds'),(r.get('usage') or {}).get('system_seconds'),r.get('scientific_failure'),r.get('technical_failure'),r.get('audit_issue')])
with (S/'PAIRED_30.csv').open('w',encoding='utf-8-sig',newline='') as out:
 w=csv.DictWriter(out,fieldnames=list(pairs[0]));w.writeheader();w.writerows(pairs)
with (S/'ARM_SUMMARY.csv').open('w',encoding='utf-8-sig',newline='') as out:
 w=csv.DictWriter(out,fieldnames=list(groups[0]));w.writeheader();w.writerows(groups)
print(json.dumps(groups,ensure_ascii=False))
