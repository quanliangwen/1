from pathlib import Path,PurePosixPath
from datetime import datetime,timezone
from fractions import Fraction
import subprocess,json,tarfile,hashlib,sys,time,csv,statistics,shutil,numpy as np
W=Path(__file__).resolve().parent;C=W/'campaign';S=W/'stage';S.mkdir(exist_ok=True);D=W.parent/'alibaba_plan2_3d_20261211_work/dataset';OLD=W.parent/'alibaba_b1_six_case_fixed_affinity_20261212_work'
HOST='junhao@10.112.162.60';R='/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_original_pilot_960001_20261212'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
code=r'''
from pathlib import Path
import json
C=Path('__R__/campaign');f=C/'FINAL.json';e=C/'CONTROLLER_FAILURE.json'
print(json.dumps(dict(final=json.loads(f.read_text()) if f.exists() else None,error=json.loads(e.read_text()) if e.exists() else None)))
'''.replace('__R__',R)
while True:
 r=subprocess.run(['ssh','-o','BatchMode=yes',HOST,'python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=30);assert r.returncode==0,r.stderr;z=json.loads(r.stdout);assert not z['error'],z['error']
 if z['final']:break
 time.sleep(20)
assert z['final']['terminal']==6;assert not C.exists();print('COLLECTING_SIX_TERMINAL_RUNS',flush=True)
code=r'''
from pathlib import Path
import json,sys,tarfile,hashlib
H=Path('__R__');C=H/'campaign';assert json.loads((C/'FINAL.json').read_text())['terminal']==6
P=json.loads((C/'PROTOCOL.json').read_text())
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|',dereference=True) as t:
 for p in sorted(C.rglob('*')):
  if p.is_file():t.add(p,arcname='campaign/'+p.relative_to(C).as_posix(),recursive=False)
 for n,h in P['source_pins'].items():
  if n.endswith('.tar.gz'):continue
  p=H/n;assert hashlib.sha256(p.read_bytes()).hexdigest()==h;t.add(p,arcname='implementation/'+n,recursive=False)
 for n in ['CASES.json','BENCHMARK_MANIFEST.json']:t.add(H/'inputs'/n,arcname='input_snapshots/'+n,recursive=False)
'''.replace('__R__',R)
with (W/'pilot_records.tar').open('xb') as out:r=subprocess.run(['ssh','-o','BatchMode=yes',HOST,'python3 -'],input=code.encode(),stdout=out,stderr=subprocess.PIPE,timeout=300)
assert r.returncode==0,r.stderr.decode()
with tarfile.open(W/'pilot_records.tar') as t:
 for m in t:
  p=PurePosixPath(m.name);assert m.isfile() and not p.is_absolute() and '..' not in p.parts
 t.extractall(W)
shutil.copytree(W/'implementation/readers',W/'readers');sys.path.insert(0,str(W/'readers'));from record_reader import record_root
P=json.loads((C/'PROTOCOL.json').read_text());final=json.loads((C/'FINAL.json').read_text());assert final['source_and_input_freeze'] and final['affinity_violations']==0 and final['over_600_count']==0
for n,h in P['source_pins'].items():
 if not n.endswith('.tar.gz'):assert sha(W/'implementation'/n)==h,n
for n,h in P['input_pins'].items():
 rel=n.removeprefix('inputs/');p=D/'processed/benchmarks'/rel if '/' in rel else W/'input_snapshots'/rel;assert sha(p)==h,n
rows=[]
for ci in range(1,7):
 p=C/'outcomes'/f'i{ci:02d}_r01.json';o=json.loads(p.read_text());a=o['audit'];root=record_root(C,o);raw=json.loads((root/'S10_search.json').read_text());m=raw['BE_RO_model'];r=dict(case=o['case'],identity=o['identity'],seed=o['seed'],cpu=o['cpu'],valid=a['valid'],whole_seconds=o['whole_seconds'],peak_RSS_MiB=o['peak_rss_bytes']/2**20,usage=o['usage'],native_clock=o['native_clock'],outcome_sha256=sha(p),archive_sha256=o['storage']['sha256'],audit_errors=a['errors'],scientific_failure=a.get('scientific_failure'),termination_reason=o.get('termination_reason'),CDF_calls=len(m['native_calls']),CDF_seconds=sum(q['elapsed'] for q in m['native_calls']),CDF_timeout_calls=sum(q['hard_timeout'] for q in m['native_calls']),array_feasible_candidates=len(m['archive']),certified_candidates=len(m['certified_pool']))
 assert raw['algorithm_version']==P['version'] and raw['seed']==960001 and not raw['lss_called'] and not m['lss_called'] and raw['eval_mode']=='fft_plus_exact_cdf_only'
 r['first_returned_cost_seconds']=a.get('first_returned_cost_seconds')
 if r['valid']:
  res=json.loads((root/'RESULT.json').read_text());assert res['selection']==a['selection'];r.update(selection=res['selection'],cost=res['cost'],certificate=res['certificate']);(S/f'i{ci:02d}_RESULT.json').write_text(json.dumps(res,indent=2)+'\n',encoding='utf-8')
 else:
  assert o['rc']!=0 and not (root/'RESULT.json').exists()
  if not r['scientific_failure'] and not r['termination_reason']:
   assert 'fft_policy_reader.py' in a.get('traceback','') and "c['start']<=c['finish']<=598.1" in a.get('traceback','') and not m['certified_pool'];r['scientific_failure']='no_exact_CDF_accepted_solution';r['audit_boundary_note']='legacy_reader_cleanup_598p1'
 rows.append(r)
freeze=dict(registered=6,created_utc=datetime.now(timezone.utc).isoformat(),future_data_accessed=False,protocol_sha256=sha(C/'PROTOCOL.json'),dataset_registry_sha256=sha(D/'SHA256SUMS.json'),rows=rows)
(S/'FROZEN_PILOT_BEFORE_OOS.json').write_text(json.dumps(freeze,indent=2)+'\n',encoding='utf-8');print('FROZEN_PILOT',flush=True)
pins=json.loads((D/'SHA256SUMS.json').read_text(encoding='utf-8'));checked={};script=D/'scripts/05_evaluate_oos_exact.py';assert sha(script)==pins['scripts/05_evaluate_oos_exact.py']['sha256']
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location('independent_packed',OLD/'exact_product.py');packed=module_from_spec(spec);spec.loader.exec_module(packed)
def verify_pools(c,s):
 base=D/'processed/benchmarks'/c['instance'];meta=json.loads((base/'instance_meta.json').read_text(encoding='utf-8'));m=c['m'];train=[];future=[]
 for i,fid in enumerate(s):
  p=base/f'{fid}_sample.txt';assert sha(p)==pins[p.relative_to(D).as_posix()]['sha256'];a=np.loadtxt(p);assert np.all(a==np.floor(a));train.append(a.astype(np.int64))
  dm=meta['selected_services'][i];j=fid//m;p=D/'processed/future_pools'/f'{dm}_tier{j:02d}.npz';rel=p.relative_to(D).as_posix()
  if rel not in checked:assert sha(p)==pins[rel]['sha256'];checked[rel]=sha(p)
  with np.load(p,allow_pickle=False) as q:assert np.all(q['timestamp']>=1260000) and np.all(q['timestamp']<1800000);future.append(q['rt'].copy())
 return train,future
def cli(c,s,cert,out,runtime):
 train,future=verify_pools(c,s)
 cmd=[sys.executable,'-B',str(script),'--instance',c['instance'],'--capacity',str(c['tmax']),'--selection',','.join(map(str,s)),'--certificate-json',str(cert),'--runtime-seconds',str(runtime),'--output',str(out)]
 q=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',timeout=300);assert q.returncode==0,(q.stdout,q.stderr);z=json.loads(out.read_text(encoding='utf-8'))
 for window,arrays in [('train',train),('future',future)]:
  n,d=packed.probability(arrays,c['tmax']);assert str(n)==z[window]['numerator'] and str(d)==z[window]['denominator']
 z['future_sample_min']=min(map(len,future));z['future_sample_max']=max(map(len,future));z['script_sha256']=sha(script);z['independent_packed_counts_match']=True
 return z
pilot=[]
for r in rows:
 q=dict(r)
 if q['valid']:
  ci=q['case']['index'];q['oos']=cli(q['case'],q['selection'],S/f'i{ci:02d}_RESULT.json',S/f'i{ci:02d}_OOS.json',q['whole_seconds']);q['train_minus_future_pp']=100*(q['oos']['train']['probability']-q['oos']['future']['probability'])
 pilot.append(q)
prior=json.loads((OLD/'stage/COMPARISON.json').read_text(encoding='utf-8'));reused=[]
for ci in range(1,7):
 rr=[r for r in prior['rows'] if r['arm']=='original' and r['case']['index']==ci];gg=[r for r in rr if r['valid']];assert len(rr)==30;selections={tuple(r['selection']) for r in gg};assert len(selections)==1;s=list(next(iter(selections)));a=min(gg,key=lambda r:r['rep']);cert=S/f'prior_i{ci:02d}_certificate.json';cert.write_text(json.dumps(a['certificate']),encoding='utf-8');z=cli(a['case'],s,cert,S/f'prior_i{ci:02d}_OOS.json',a['whole_seconds'])
 assert z['train']['probability']==gg[0]['training']['probability'] and z['future']['probability']==gg[0]['future']['probability'];reused.append(dict(case=a['case'],registered=30,valid=len(gg),cost=a['cost'],mean_seconds=statistics.mean(r['whole_seconds'] for r in rr),oos=z,train_minus_future_pp=100*(z['train']['probability']-z['future']['probability']),source_comparison_sha256=sha(OLD/'stage/COMPARISON.json'),source_commit='85960c6c456b234f0d905fae27ef4d815369ea51',new_solver_runs_started=False))
payload=dict(schema='original_B1_pilot_and_packaged_exact_OOS_v1',created_utc=datetime.now(timezone.utc).isoformat(),pilot_seed=960001,actual_new_solver_runs=6,reused_original_runs=180,packaged_evaluator_sha256=sha(script),frozen_before_oos_sha256=sha(S/'FROZEN_PILOT_BEFORE_OOS.json'),pilot=pilot,reused_30_per_case=reused,checked_future_pool_hashes=checked,probability_scope='Exact independent empirical marginal product; OOS-RCL here is not a statistical lower confidence bound',no_oos_based_parameter_changes=True,holdout_status='Previously evaluated holdout; repair/read/evaluator validation, not a new blind test')
(S/'RESULTS.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');shutil.copy2(C/'PROTOCOL.json',S/'PROTOCOL.json');shutil.copy2(C/'FINAL.json',S/'PILOT_FINAL.json');shutil.copy2(script,S/'05_evaluate_oos_exact.py')
with (S/'PILOT_SIX_CASES.csv').open('w',encoding='utf-8-sig',newline='') as f:
 fields=['case','instance','T_ms','seed','valid','cost','training_exact','future_exact','future_pass_099','train_minus_future_pp','seconds','peak_RSS_MiB','CDF_timeout_calls','failure'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
 for r in pilot:
  z=r.get('oos',{});w.writerow(dict(case=r['case']['index'],instance=r['case']['instance'],T_ms=r['case']['tmax'],seed=960001,valid=r['valid'],cost=r.get('cost'),training_exact=z.get('train',{}).get('probability'),future_exact=z.get('future',{}).get('probability'),future_pass_099=z.get('future',{}).get('strict_p99_pass'),train_minus_future_pp=r.get('train_minus_future_pp'),seconds=r['whole_seconds'],peak_RSS_MiB=r['peak_RSS_MiB'],CDF_timeout_calls=r['CDF_timeout_calls'],failure=r.get('scientific_failure') or r.get('termination_reason')))
with (S/'REUSED_THIRTY_PER_CASE.csv').open('w',encoding='utf-8-sig',newline='') as f:
 fields=['case','instance','T_ms','registered','valid','cost','training_exact','future_exact','train_minus_future_pp','mean_seconds','source_commit'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
 for r in reused:w.writerow(dict(case=r['case']['index'],instance=r['case']['instance'],T_ms=r['case']['tmax'],registered=30,valid=r['valid'],cost=r['cost'],training_exact=r['oos']['train']['probability'],future_exact=r['oos']['future']['probability'],train_minus_future_pp=r['train_minus_future_pp'],mean_seconds=r['mean_seconds'],source_commit=r['source_commit']))
print(json.dumps(dict(status='PASS_PACKAGED_EXACT_OOS_AND_INDEPENDENT_COUNTS',pilot_valid=sum(r['valid'] for r in pilot),pilot_future_pass=sum(r.get('oos',{}).get('future',{}).get('strict_p99_pass',False) for r in pilot),reused_valid=sum(r['valid'] for r in reused)),ensure_ascii=True),flush=True)
