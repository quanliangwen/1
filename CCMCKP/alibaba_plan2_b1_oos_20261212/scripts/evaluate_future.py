from pathlib import Path
from datetime import datetime,timezone
from fractions import Fraction as F
import json,hashlib,csv,statistics,time,sys,os
import numpy as np
from exact_product import record
W=Path(os.environ.get('CCMCKP_WORK',str(Path(__file__).resolve().parent)));S=Path(os.environ.get('CCMCKP_RESULT_DIR',str(W/'stage')));D=Path(os.environ.get('CCMCKP_DATASET',r'E:/codex/CCMCKP/alibaba_plan2_3d_20261211_work/dataset'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
frozen=S/'FROZEN_SOLUTIONS_BEFORE_OOS.json';z=json.loads(frozen.read_text(encoding='utf-8'));assert z['future_pools_opened'] is False and z['registered']==180
assert not (S/'OOS_EVALUATION.json').exists(),'Never silently overwrite future evaluation'
pins=json.loads((D/'SHA256SUMS.json').read_text(encoding='utf-8'));assert sha(D/'SHA256SUMS.json')==z['dataset_checksum_registry_sha256']
checked={};train_cache={};future_cache={};results=[];pool_counts={};opened_at=datetime.now(timezone.utc).isoformat()
def check(p):
 rel=p.relative_to(D).as_posix()
 if rel not in checked:
  h=sha(p);assert h==pins[rel]['sha256'] and p.stat().st_size==pins[rel]['bytes'],rel
  checked[rel]=h
def samples(instance,fid):
 key=(instance,fid)
 if key not in train_cache:
  p=D/'processed/benchmarks'/instance/f'{fid}_sample.txt';check(p)
  atoms=[F(v) for v in p.read_text().split()];assert all(a.denominator==1 and 0<a<=65535 for a in atoms)
  train_cache[key]=np.array([a.numerator for a in atoms],dtype=np.int64)
 return train_cache[key]
def future(item):
 key=(item['dm'],item['tier_j'])
 if key not in future_cache:
  p=D/'processed/future_pools'/f'{key[0]}_tier{key[1]:02d}.npz';check(p)
  with np.load(p,allow_pickle=False) as pool:
   assert np.all(pool['timestamp']>=1260000) and np.all(pool['timestamp']<1800000)
   future_cache[key]=pool['rt'].copy();pool_counts[p.name]=len(pool['rt'])
 return future_cache[key]
prob_cache={};metas={}
for r in z['rows']:
 q=dict(r);c=r['case'];instance=c['instance'];q['representative']=r['identity'] in z['representative_ids']
 if r['valid']:
  if instance not in metas:
   p=D/'processed/benchmarks'/instance/'instance_meta.json';check(p);metas[instance]=json.loads(p.read_text(encoding='utf-8'))
  items={v['factor_id']:v for v in metas[instance]['items']};s=r['selection'];key=(instance,tuple(s),c['tmax'])
  if key not in prob_cache:
   train=record([samples(instance,i) for i in s],c['tmax']);assert all(len(samples(instance,i))==c['L'] for i in s)
   holdout=record([future(items[i]) for i in s],c['tmax']);prob_cache[key]=(train,holdout)
  train,holdout=prob_cache[key];cert=r['certificate'];n=int(train['numerator']);d=int(train['denominator'])
  assert d==c['L']**c['m'] and int(cert['lower_numerator'])*d<=n*int(cert['denominator'])<=int(cert['upper_numerator'])*d
  assert train['passes_099']
  q.update(training=train,future=holdout,future_sample_min=min(len(future(items[i])) for i in s),future_sample_max=max(len(future(items[i])) for i in s))
 results.append(q)
 print('EVALUATED',r['identity'],'valid',r['valid'],flush=True)
groups=[]
for ci in range(1,7):
 rr=[r for r in results if r['case']['index']==ci];gg=[r for r in rr if r['valid']];costs=[r['cost'] for r in gg];pp=[r['future']['probability'] for r in gg]
 groups.append(dict(case=rr[0]['case'],registered=30,valid=len(gg),scientific_failures=sum(bool(r.get('scientific_failure')) for r in rr),technical_failures=sum(bool(r.get('technical_failure')) for r in rr),audit_issue_count=sum(bool(r.get('audit_issue')) for r in rr),all_failures=30-len(gg),cost_mean=statistics.mean(costs) if costs else None,cost_sd=statistics.stdev(costs) if len(costs)>1 else None,cost_min=min(costs) if costs else None,training_pass_count=sum(r['training']['passes_099'] for r in gg),future_pass_count=sum(r['future']['passes_099'] for r in gg),future_probability_mean=statistics.mean(pp) if pp else None,future_probability_min=min(pp) if pp else None,future_probability_max=max(pp) if pp else None,whole_seconds_mean=statistics.mean(r['whole_seconds'] for r in rr)))
rep=[r for r in results if r['representative']]
payload=dict(schema='CCMCKP_B1_fixed_solution_empirical_future_evaluation_v1',frozen_solutions_sha256=sha(frozen),first_future_pool_read_utc=opened_at,completed_utc=datetime.now(timezone.utc).isoformat(),algorithm=z['algorithm'],exact_engine_sha256=sha(Path(__file__).resolve().parent/'exact_product.py'),representative_selection_uses_future=False,strict_event='sum<T',threshold='99/100',cost_units='relative proxy cost; not USD',probability_scope='Exact independent empirical marginal product; not observed end-to-end production SLA, not confidence lower bound',unique_probability_evaluations=len(prob_cache),checked_dataset_files=checked,selected_future_pool_sizes=pool_counts,rows=results,groups=groups,representatives=rep)
(S/'OOS_EVALUATION.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
fields=['run_id','case_index','m','N','L','intensity','T_ms','rep','seed','valid','scientific_failure','technical_failure','audit_issue','cost_proxy','training_probability','future_probability','training_pass_099','future_pass_099','representative','future_sample_min','future_sample_max','whole_seconds','first_returned_cost_seconds','selection']
def flat(r):
 c=r['case'];return [r['identity'],c['index'],c['m'],c['N'],c['L'],c['intensity'],c['tmax'],r['rep'],r['seed'],r['valid'],r.get('scientific_failure'),r.get('technical_failure'),r.get('audit_issue'),r.get('cost'),r.get('training',{}).get('probability'),r.get('future',{}).get('probability'),r.get('training',{}).get('passes_099'),r.get('future',{}).get('passes_099'),r['representative'],r.get('future_sample_min'),r.get('future_sample_max'),r['whole_seconds'],r.get('first_returned_cost_seconds'),json.dumps(r.get('selection'))]
for name,rows in [('ALL_180_RUNS.csv',results),('SIX_FIXED_SOLUTIONS.csv',rep)]:
 with (S/name).open('w',encoding='utf-8-sig',newline='') as fp:
  w=csv.writer(fp);w.writerow(fields);w.writerows(map(flat,rows))
print('COMPLETE',len(rep),'representatives; future passes',sum(r['future']['passes_099'] for r in rep))
