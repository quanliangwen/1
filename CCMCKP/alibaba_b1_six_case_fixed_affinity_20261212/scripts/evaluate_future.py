from pathlib import Path
from fractions import Fraction as F
from datetime import datetime,timezone
import json,hashlib,csv,statistics,numpy as np
from exact_product import probability
W=Path(__file__).resolve().parent;S=W/'stage';D=W.parent/'alibaba_plan2_3d_20261211_work/dataset';O=W.parent/'alibaba_b1_lattice_fix_20261212_work';H=W.parent/'alibaba_plan2_b1_oos_20261212_work'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
fp=S/'FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json';f=json.loads(fp.read_text(encoding='utf-8'));assert f['registered']==300 and not f['future_data_accessed'];assert not (S/'COMPARISON.json').exists()
prior_path=O/'stage/COMPARISON.json';prior=json.loads(prior_path.read_text(encoding='utf-8'));prior_f=O/'stage/FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json';assert sha(prior_f)==prior['frozen_schemes_sha256']
P=json.loads((W/'campaign/PROTOCOL.json').read_text(encoding='utf-8'));oldp=json.loads((O/'campaign/PROTOCOL.json').read_text(encoding='utf-8'));assert P['binary_sha256']==oldp['binary_sha256'] and P['pairs']==oldp['pairs']
pins=json.loads((D/'SHA256SUMS.json').read_text(encoding='utf-8'));assert sha(D/'SHA256SUMS.json')==f['dataset_registry_sha256'];checked={};tr={};fu={};cache={};meta={};rows=[];opened=datetime.now(timezone.utc).isoformat()
def check(p):
 rel=p.relative_to(D).as_posix()
 if rel not in checked:assert sha(p)==pins[rel]['sha256'] and p.stat().st_size==pins[rel]['bytes'];checked[rel]=sha(p)
def arrays(c,s,window):
 base=D/'processed/benchmarks'/c['instance']
 if c['instance'] not in meta:
  p=base/'instance_meta.json';check(p);meta[c['instance']]={i['factor_id']:i for i in json.loads(p.read_text(encoding='utf-8'))['items']}
 result=[]
 for fid in s:
  if window=='train':
   key=(c['instance'],fid)
   if key not in tr:
    p=base/f'{fid}_sample.txt';check(p);vs=[F(v) for v in p.read_text(encoding='utf-8').split()];assert len(vs)==c['L'] and all(v.denominator==1 and v>0 for v in vs);tr[key]=np.array([v.numerator for v in vs],dtype=np.int64)
   result.append(tr[key])
  else:
   i=meta[c['instance']][fid];key=(i['dm'],i['tier_j'])
   if key not in fu:
    p=D/'processed/future_pools'/f'{key[0]}_tier{key[1]:02d}.npz';check(p)
    with np.load(p,allow_pickle=False) as z:assert np.all(z['timestamp']>=1260000) and np.all(z['timestamp']<1800000);fu[key]=z['rt'].copy()
   result.append(fu[key])
 return result
def evaluate(a,T):
 n,d=probability(a,T);return dict(numerator=str(n),denominator=str(d),probability=n/d,passes_099=n*100>=99*d)
current=list(f['rows'])
for r in prior['rows']:
 if r['arm'] not in ['original','repaired']:continue
 q=dict(r);q['identity']='i06_'+r['identity'];q['case']=oldp['case'];q['reused_previous_campaign']=True;current.append(q)
assert len(current)==360
for r in current:
 q=dict(r);c=r['case'];key=(c['instance'],c['tmax'],tuple(r.get('selection',[])))
 q['representative']=(r['identity']==f['representatives'][str(c['index'])+'_'+r['arm']]) if c['index']<6 else r['representative']
 if r['valid']:
  if key not in cache:cache[key]=(evaluate(arrays(c,r['selection'],'train'),c['tmax']),evaluate(arrays(c,r['selection'],'future'),c['tmax']))
  train,future=cache[key];z=r['certificate'];n=int(train['numerator']);d=int(train['denominator']);assert int(z['lower_numerator'])*d<=n*int(z['denominator'])<=int(z['upper_numerator'])*d and train['passes_099']
  if c['index']==6:assert r['training']==train and r['future']==future
  q.update(training=train,future=future,future_sample_min=min(map(len,arrays(c,r['selection'],'future'))),future_sample_max=max(map(len,arrays(c,r['selection'],'future'))))
 rows.append(q)
histpath=H/'stage/OOS_EVALUATION.json';hist=json.loads(histpath.read_text(encoding='utf-8'))
for r in hist['rows']:
 q=dict(r);q.update(arm='historical_original',identity='historical_'+r['identity'],cpu=None,usage=None,native_CDF_elapsed=None,native_CDF_timeout_calls=None);rows.append(q)
assert len(rows)==540
rows.sort(key=lambda r:(r['case']['index'],['historical_original','original','repaired'].index(r['arm']),r['rep']))
groups=[];pairs=[]
for ci in range(1,7):
 for arm in ['historical_original','original','repaired']:
  rr=[r for r in rows if r['arm']==arm and r['case']['index']==ci];gg=[r for r in rr if r['valid']];assert len(rr)==30
  def mean(v):return statistics.mean(v) if v else None
  cost=[r['cost'] for r in gg];tp=[r['training']['probability'] for r in gg];vp=[r['future']['probability'] for r in gg]
  groups.append(dict(case_index=ci,m=rr[0]['case']['m'],N=20,L=rr[0]['case']['L'],intensity=rr[0]['case']['intensity'],T_ms=rr[0]['case']['tmax'],arm=arm,registered=30,valid=len(gg),failed=30-len(gg),cost_mean=mean(cost),cost_sd=statistics.stdev(cost) if len(cost)>1 else None,cost_min=min(cost) if cost else None,cost_max=max(cost) if cost else None,training_probability_mean=mean(tp),training_probability_min=min(tp) if tp else None,training_probability_max=max(tp) if tp else None,future_probability_mean=mean(vp),future_probability_min=min(vp) if vp else None,future_probability_max=max(vp) if vp else None,future_pass_count=sum(r['future']['passes_099'] for r in gg),mean_seconds=mean([r['whole_seconds'] for r in rr]),mean_CDF_seconds=mean([r['native_CDF_elapsed'] for r in rr]) if arm!='historical_original' else None,CDF_timeout_calls=sum(r['native_CDF_timeout_calls'] for r in rr) if arm!='historical_original' else None,resource_scope='historical_mixed_shared_resources' if arm=='historical_original' else 'NON_EXCLUSIVE_FIXED_AFFINITY',reused_case6=(ci==6 and arm!='historical_original')))
 for rep in range(1,31):
  a=next(r for r in rows if r['case']['index']==ci and r['arm']=='original' and r['rep']==rep);b=next(r for r in rows if r['case']['index']==ci and r['arm']=='repaired' and r['rep']==rep);assert a['seed']==b['seed'] and a['cpu']==b['cpu']
  pairs.append(dict(case_index=ci,rep=rep,seed=a['seed'],cpu=a['cpu'],order=a['pair_order'],original_valid=a['valid'],repaired_valid=b['valid'],original_cost=a.get('cost'),repaired_cost=b.get('cost'),cost_change=b['cost']-a['cost'] if a['valid'] and b['valid'] else None,original_seconds=a['whole_seconds'],repaired_seconds=b['whole_seconds'],original_future=a.get('future',{}).get('probability'),repaired_future=b.get('future',{}).get('probability')))
payload=dict(schema='B1_six_case_fixed_affinity_comparison_v1',frozen_schemes_sha256=sha(fp),reused_case6_comparison_sha256=sha(prior_path),historical_source_sha256=sha(histpath),evaluation_started_utc=opened,completed_utc=datetime.now(timezone.utc).isoformat(),future_used_for_selection=False,holdout_status='Repair validation on the same previously evaluated holdout, not a new blind test',probability_scope='Independent empirical marginal product, strict sum<T; not observed native end-to-end production SLA',cost_scope='frozen relative cost proxy, not USD',unique_controlled_selections=len(cache),checked_dataset_files=checked,groups=groups,rows=rows,paired_rows=pairs)
(S/'COMPARISON.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def csvwrite(name,rr):
 with (S/name).open('w',encoding='utf-8-sig',newline='') as out:
  w=csv.DictWriter(out,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
csvwrite('ARM_SUMMARY.csv',groups);csvwrite('PAIRED_180.csv',pairs)
flat=[]
for r in rows:flat.append(dict(case_index=r['case']['index'],m=r['case']['m'],N=20,L=r['case']['L'],intensity=r['case']['intensity'],T_ms=r['case']['tmax'],identity=r['identity'],arm=r['arm'],rep=r['rep'],seed=r['seed'],cpu=r.get('cpu'),valid=r['valid'],cost=r.get('cost'),training_probability=r.get('training',{}).get('probability'),future_probability=r.get('future',{}).get('probability'),future_pass_099=r.get('future',{}).get('passes_099'),whole_seconds=r['whole_seconds'],native_CDF_elapsed=r.get('native_CDF_elapsed'),native_CDF_timeout_calls=r.get('native_CDF_timeout_calls'),failure=r.get('technical_failure') or r.get('scientific_failure') or r.get('audit_issue')))
csvwrite('ALL_540_RUNS.csv',flat);csvwrite('CONTROLLED_360_RUNS.csv',[r for r in flat if r['arm']!='historical_original']);csvwrite('HISTORICAL_180_RUNS.csv',[r for r in flat if r['arm']=='historical_original'])
print(json.dumps(groups,ensure_ascii=False))
