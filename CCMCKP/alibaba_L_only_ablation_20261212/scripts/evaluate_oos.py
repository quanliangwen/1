from pathlib import Path
from datetime import datetime,timezone
from importlib.util import spec_from_file_location,module_from_spec
import json,hashlib,csv,numpy as np,sys
sys.dont_write_bytecode=True
W=Path(__file__).resolve().parent;S=W/'stage';D=W.parent/'alibaba_plan2_3d_20261211_work/dataset';O=W.parent/'alibaba_b1_six_case_fixed_affinity_20261212_work'
spec=spec_from_file_location('packed',O/'exact_product.py');pmod=module_from_spec(spec);spec.loader.exec_module(pmod)
spec=spec_from_file_location('ordinary',D/'scripts/05_evaluate_oos_exact.py');ordinary=module_from_spec(spec);spec.loader.exec_module(ordinary)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();fpath=S/'FROZEN_SOLUTIONS_BEFORE_OOS.json';f=json.loads(fpath.read_text(encoding='utf-8'));assert f['registered']==720 and not f['future_values_read'];assert not (S/'OOS_EVALUATION.json').exists()
plan=json.loads((W/'ANALYSIS_PLAN.json').read_text());F=json.loads((W/'INPUTS_FROZEN.json').read_text());B=json.loads((W/'BASE_FROZEN.json').read_text());DM=json.loads((W/'DRAW_MANIFEST.json').read_text());reg=json.loads((D/'SHA256SUMS.json').read_text(encoding='utf-8'));assert sha(D/'SHA256SUMS.json')==B['dataset_registry_sha256']
assert sha(D/'scripts/05_evaluate_oos_exact.py')==reg['scripts/05_evaluate_oos_exact.py']['sha256'];traincache={};futurecache={};drawcache={};checked={};future_results={};rows=[];started=datetime.now(timezone.utc).isoformat()
def check(p):
 rel=p.relative_to(D).as_posix()
 if rel not in checked:assert sha(p)==reg[rel]['sha256'];checked[rel]=sha(p)
def source(r):
 c=r['case'];rep=r['rep'];a=next(a for a in B['base_instances'] if a['m']==c['m'])
 if rep not in drawcache:
  p=W/'draws'/f'draw_{rep:02d}.npz';assert sha(p)==DM['draw_hashes'][p.name]
  with np.load(p,allow_pickle=False) as z:drawcache[rep]=z['pool_indices'].copy()
 train=[];future=[];m=c['m'];L=c['L']
 for i,fid in enumerate(r['selection']):
  assert fid%m==i;j=fid//m;dm=a['selected_services'][i];key=(dm,j)
  if key not in traincache:
   p=D/'processed/cleaned_training_pools'/f'{dm}_tier{j:02d}.npz';check(p)
   with np.load(p,allow_pickle=False) as z:assert np.all(z['timestamp']<1260000);traincache[key]=z['rt'].copy()
  ix=np.sort(drawcache[rep][i*20+j,:L]);train.append(traincache[key][ix])
  if key not in futurecache:
   p=D/'processed/future_pools'/f'{dm}_tier{j:02d}.npz';check(p)
   with np.load(p,allow_pickle=False) as z:assert np.all(z['timestamp']>=1260000) and np.all(z['timestamp']<1800000);futurecache[key]=z['rt'].copy()
  future.append(futurecache[key])
 return train,future
def record(a,T):
 n,d=pmod.probability(a,T);return dict(numerator=str(n),denominator=str(d),probability=n/d,passes_099=n*100>=d*99)
for k,r in enumerate(f['rows'],1):
 q=dict(r)
 if r['valid']:
  c=r['case'];train,future=source(r);tr=record(train,c['tmax']);cert=r['certificate'];assert tr['numerator']==cert['lower_numerator'] and tr['denominator']==cert['denominator'] and tr['passes_099']
  key=str(c['base_case_index'])+':'+','.join(map(str,r['selection']))
  if key not in future_results:
   ft=record(future,c['tmax']);ind=ordinary.product_probability(future,c['tmax']);assert ind['numerator']==ft['numerator'] and ind['denominator']==ft['denominator'];future_results[key]=ft
  ft=future_results[key];q.update(training=tr,future=ft,future_n_min=min(map(len,future)),future_n_max=max(map(len,future)),future_evaluated_once_per_identical_selection=True)
 rows.append(q)
 if k%30==0:print('EVALUATED',k,'unique_future_schemes',len(future_results),flush=True)
out=dict(schema='L_only_all_runs_exact_training_and_OOS_v1',registered=720,evaluation_started_utc=started,completed_utc=datetime.now(timezone.utc).isoformat(),frozen_schemes_sha256=sha(fpath),analysis_plan_sha256=sha(W/'ANALYSIS_PLAN.json'),no_future_used_for_sampling_cost_T_or_search=True,ordinary_future_DP_equals_independent_packed_counts=True,unique_future_schemes=len(future_results),checked_source_files=checked,rows=rows)
(S/'OOS_EVALUATION.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
flat=[]
for r in rows:
 c=r['case'];flat.append(dict(identity=r['identity'],base_case_index=c['base_case_index'],m=c['m'],N=20,L=c['L'],intensity=c['intensity'],T_ms=c['tmax'],rep=r['rep'],seed=r['seed'],cpu=r['cpu'],valid=r['valid'],cost=r.get('cost'),training_probability=r.get('training',{}).get('probability'),future_probability=r.get('future',{}).get('probability'),future_pass_099=r.get('future',{}).get('passes_099'),whole_seconds=r['whole_seconds'],peak_RSS_MiB=r['peak_RSS_MiB'],first_returned_cost_seconds=r['first_returned_cost_seconds'],failure=r.get('scientific_failure') or r.get('termination_reason')))
with (S/'ALL_720_RUNS.csv').open('w',encoding='utf-8-sig',newline='') as file:w=csv.DictWriter(file,fieldnames=list(flat[0]));w.writeheader();w.writerows(flat)
print('PASS_ALL_720_EXACT_TRAIN_AND_OOS',len(future_results),flush=True)
