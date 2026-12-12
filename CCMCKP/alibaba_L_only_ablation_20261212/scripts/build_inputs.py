"""Construct paired real training draws. Frozen costs/T/maps, no holdout reads."""
from pathlib import Path
from datetime import datetime,timezone
import numpy as np,json,hashlib,tarfile,io,sys,itertools,time
W=Path(__file__).resolve().parent;D=W.parent/'alibaba_plan2_3d_20261211_work/dataset';B=json.loads((W/'BASE_FROZEN.json').read_text(encoding='utf-8'))
assert not (W/'INPUTS_FROZEN.json').exists()
def guard(event,args):
 if event=='open' and isinstance(args[0],(str,bytes)):
  p=Path(args[0]).resolve()
  if any(s in ['future_pools','holdout','holdout_by_service','raw'] for s in p.parts):raise PermissionError('L ablation construction cannot read holdout/raw')
  if str(p).startswith(str(D.resolve())):
   mode,flags=args[1:3]
   if (isinstance(mode,str) and any(s in mode for s in 'wax+')) or (isinstance(flags,int) and flags&3):raise PermissionError('Frozen original dataset is read-only')
sys.addaudithook(guard)
sha=lambda b:hashlib.sha256(b).hexdigest();reg=json.loads((D/'SHA256SUMS.json').read_text(encoding='utf-8'));sel=json.loads((D/'metadata/SELECTION_FROZEN_3D.json').read_text(encoding='utf-8'))
assert sha((D/'SHA256SUMS.json').read_bytes())==B['dataset_registry_sha256']
pool=[];pool_hashes={};master_folder=W/'draws';master_folder.mkdir(exist_ok=True)
for i,s in enumerate(sel['selected_services']):
 for j in range(20):
  p=D/'processed/cleaned_training_pools'/f"{s['dm']}_tier{j:02d}.npz";rel=p.relative_to(D).as_posix();assert sha(p.read_bytes())==reg[rel]['sha256'];pool_hashes[rel]=reg[rel]['sha256']
  with np.load(p,allow_pickle=False) as z:
   rt=z['rt'].copy();ts=z['timestamp'];sr=z['source_row'];assert len(rt)>=1800 and np.all(rt>0) and np.all(rt<=60000) and np.all(ts<1260000)
   assert np.array_equal(np.lexsort((sr,ts)),np.arange(len(rt)))
  pool.append(rt)
 print('LOADED_TRAINING_SERVICE',i+1,flush=True)
assert len(pool)==1200
encode=np.array([(str(i)+'\n').encode() for i in range(60001)],dtype=object);records=[];all_hashes={};draw_hashes={};instance_info={};master_manifest={};indexbytes=0
def blob(t,name,b):
 ti=tarfile.TarInfo(name);ti.size=len(b);ti.mtime=0;ti.mode=0o644;t.addfile(ti,io.BytesIO(b));all_hashes[name]=sha(b)
def hard(t,name,target,h):
 ti=tarfile.TarInfo(name);ti.type=tarfile.LNKTYPE;ti.linkname=target;ti.mtime=0;ti.mode=0o644;t.addfile(ti);all_hashes[name]=h
def js(z):return (json.dumps(z,separators=(',',':'),ensure_ascii=False)+'\n').encode()
archive=W/'Alibaba_L_Only_Paired_Training_Inputs_20261212.tar.gz';assert not archive.exists()
orders=list(itertools.permutations(B['L_levels']));rng=np.random.default_rng(2026121248);rng.shuffle(orders)
# First 24 repetitions contain all orders; the last six are three reverse pairs.
tail=orders[:3]+[x[::-1] for x in orders[:3]];orders=orders+tail;assert len(orders)==30
plan=dict(schema='paired_training_draws_L_ablation_analysis_v1',created_utc=datetime.now(timezone.utc).isoformat(),repeat_unit='30 independently sampled training-draw / solver-seed pairs, conditional on fixed pools',draw_master_seed=20261212,draw_seed_sequence='[20261212,4800,rep,numeric_dm,tier]',solver_seeds=list(range(960001,960031)),paired_L_levels=B['L_levels'],same_solver_seed_and_CPU_within_pair=True,nested_without_replacement=True,costs_T_and_tier_membership_fixed=True,primary_metric='gplus=max(p_train_exact-p_future_exact,0)',secondary_metrics=['signed_gap=p_train-p_future','shortfall=max(0,.99-p_future)','future_probability','cost','valid_return_rate','unconditional_OOS_attainment=valid_return AND p_future>=.99'],planned_comparisons=18,comparison_family='six fixed base cases x (1000vs500,1500vs500,1800vs500)',primary_test='one-sided exact paired sign test of whether gplus decreases more often than increases, excluding exact rational ties; H0 P(improve|non-tie)<=.5',primary_multiple_test_correction='Holm step-down across all18 comparisons at familywise alpha=.05',mean_effect_interval='100000 paired bootstrap resamples of the30 repeat indices, percentile95CI, fixed seed2026121249; descriptive interval, not a population probability bound',pvalue_not_a_test_of_mean_effect=True,missing_run_policy='No reruns or imputation. Attainment denominator30 includes failed solver runs. Probabilities/cost valid-only; paired tests complete pairs with missing counts explicitly disclosed and no unconditional generalization claim when any pair is missing.',decision_rule='case-specific evidence of typical gplus decrease requires positive mean decrease, Holm p<.05, and all30 pairs valid; report all18 outcomes regardless of sign',monotonic_trend_not_assumed=True,old_L500_eight_cases_excluded=True,existing_holdout_previously_evaluated=True,scope='conditional on these frozen semi-synthetic cases and empirical marginal pools, not production joint-request SLA or population coverage',methods_sources=['https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/signtest.htm','https://www.jstor.org/stable/4615733'])
(W/'ANALYSIS_PLAN.json').write_bytes(js(plan));(W/'PAIRED_ORDER.json').write_bytes(js({str(i+1):list(x) for i,x in enumerate(orders)}))
start=time.monotonic()
with tarfile.open(archive,'w:gz',compresslevel=1,format=tarfile.PAX_FORMAT) as t:
 for a in B['base_instances']:
  for n in ['cost.txt','node_to_factor.pkl']:blob(t,'anchors/'+a['base_instance']+'/'+n,(W/'base'/a['base_instance']/n).read_bytes())
 for rep in range(1,31):
  draw=np.empty((1200,1800),dtype=np.uint32)
  for i,s in enumerate(sel['selected_services']):
   for j in range(20):
    slot=i*20+j;ix=np.random.default_rng(np.random.SeedSequence([20261212,4800,rep,int(s['dm'].split('_')[1]),j])).choice(len(pool[slot]),1800,replace=False)
    assert len(np.unique(ix))==1800;draw[slot]=ix
  dp=master_folder/f'draw_{rep:02d}.npz';np.savez_compressed(dp,pool_indices=draw);draw_hashes[dp.name]=sha(dp.read_bytes());indexbytes+=dp.stat().st_size
  rep_manifest={}
  for a in B['base_instances']:
   m=a['m']
   for L in B['L_levels']:
    name=f'ALIL_{m}_20_{L}_d{rep:02d}_';pins={};prefix='inputs/'+name+'/'
    for n,h in [('cost.txt',a['fixed_cost_sha256']),('node_to_factor.pkl',a['fixed_node_map_sha256'])]:hard(t,prefix+n,'anchors/'+a['base_instance']+'/'+n,h);pins[n]=h
    for i in range(m):
     for j in range(20):
      slot=i*20+j;ix=np.sort(draw[slot,:L]);values=pool[slot][ix];b=b''.join(encode[values]);fid=j*m+i;n=f'{fid}_sample.txt';blob(t,prefix+n,b);pins[n]=sha(b)
    rep_manifest[name]=pins;instance_info[name]=dict(m=m,N=20,L=L,draw_rep=rep,base_instance=a['base_instance'],selected_services=a['selected_services'])
    for base in a['cases']:
     ci=(base['index']-1)*4+B['L_levels'].index(L)+1;case=dict(index=ci,base_case_index=base['index'],instance=name,m=m,N=20,L=L,intensity=base['intensity'],tmax=base['tmax'],strict_event='sum<T',draw_rep=rep)
     records.append(dict(identity=f"b{base['index']:02d}_L{L:04d}_r{rep:02d}",rep=rep,seed=960000+rep,cpu=B['cpu_assignment'][rep-1],case=case))
  blob(t,f'input_manifests/draw{rep:02d}.json',js(rep_manifest));master_manifest.update(rep_manifest)
  (W/'BUILD_PROGRESS.json').write_bytes(js(dict(completed_draws=rep,registered_runs=len(records),elapsed_seconds=time.monotonic()-start,draw_index_bytes=indexbytes)))
  print('BUILT_PAIRED_DRAW',rep,'elapsed',round(time.monotonic()-start,1),flush=True)
 assert len(records)==720 and len(master_manifest)==360
 blob(t,'inputs/CASES.json',js([r['case'] for r in records]));blob(t,'RUN_REGISTRY.json',js(records));blob(t,'BASE_FROZEN.json',(W/'BASE_FROZEN.json').read_bytes());blob(t,'ANALYSIS_PLAN.json',(W/'ANALYSIS_PLAN.json').read_bytes());blob(t,'PAIRED_ORDER.json',(W/'PAIRED_ORDER.json').read_bytes())
 # The inventory inventories the files preceding it, and is itself pinned by SHA.
 inventory=js(all_hashes);ti=tarfile.TarInfo('TRAINING_FILE_SHA256.json');ti.size=len(inventory);ti.mtime=0;ti.mode=0o644;t.addfile(ti,io.BytesIO(inventory))
(W/'TRAINING_FILE_SHA256.json').write_bytes(inventory);(W/'RUN_REGISTRY.json').write_bytes(js(records));(W/'INSTANCE_INFO.json').write_bytes(js(instance_info));(W/'DRAW_MANIFEST.json').write_bytes(js(dict(draw_hashes=draw_hashes,training_pool_hashes=pool_hashes,master_seed=20261212,seed_sequence=plan['draw_seed_sequence'],pool_indices_order='each cleaned_training_pool sorted by timestamp then source_row',master_slot='i*20+j',factor_id='j*m+i')))
h=hashlib.sha256()
with archive.open('rb') as f:
 for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
payload=dict(status='PASS_PAIRED_INPUTS_FROZEN_BEFORE_SOLVER_AND_OOS',created_utc=datetime.now(timezone.utc).isoformat(),archive=archive.name,archive_bytes=archive.stat().st_size,archive_sha256=h.hexdigest(),inventory_sha256=sha(inventory),inventory_files=len(all_hashes),instances=360,registered_solver_runs=720,training_draws=30,base_sha256=sha((W/'BASE_FROZEN.json').read_bytes()),analysis_plan_sha256=sha((W/'ANALYSIS_PLAN.json').read_bytes()),draw_manifest_sha256=sha((W/'DRAW_MANIFEST.json').read_bytes()),no_future_values_read=True,cost_node_bytes_fixed=True,nested_true_source_indices=True,L_only_design=True,encoding='integer decimal RT in ms, no sample-value transformation',elapsed_seconds=time.monotonic()-start)
(W/'INPUTS_FROZEN.json').write_bytes(js(payload));print(json.dumps(payload),flush=True)
