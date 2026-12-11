from pathlib import Path
import json,subprocess,os,hashlib
H=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/us_bts_sfe_20261211')
assert json.loads((H/'REGRESSION_VERIFIED.json').read_text())['status']=='PASS'
C=H/'campaign_final_30seeds';C.mkdir(exist_ok=False)
for name in ['runs','logs','outcomes']:(C/name).mkdir()
old=H.parent/'be_ro_b1_v24_eval_fft_cdf_nosubcap_20261210/build/ccmckp_s10';new=H/'build/ccmckp_s10'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
cases=json.loads((H/'final_benchmarks/CASES_BTS.json').read_text());seeds=json.loads((H/'PROTOCOL_FROZEN.json').read_text())['search_seeds']
methods=dict(B1_original=dict(binary=str(old),extra=[],output_num=99,output_den=100),B1_SFE_fixed_0995=dict(binary=str(new),extra=['--sfe-archive','1','--p-out','995/1000'],output_num=995,output_den=1000))
p=dict(methods=methods,cases=cases,seeds=seeds,registered=len(methods)*len(cases)*len(seeds),max_parallel=16,seconds=600,
       protocol_sha256=sha(H/'PROTOCOL_FROZEN.json'),binary_sha256={k:sha(Path(v['binary'])) for k,v in methods.items()},
       manifest_sha256=sha(H/'final_benchmarks/BENCHMARK_MANIFEST.json'),scope='Original nominal baseline and predeclared fixed .995 SFE only; calibration not run because 2022-only SLA prerequisite failed. No p-star.',holdout_access=False)
(C/'CAMPAIGN_PROTOCOL.json').write_text(json.dumps(p,indent=2))
controller=r'''from pathlib import Path
import json,subprocess,os,time,hashlib,shutil,signal
C=Path(__file__).resolve().parent;H=C.parent;P=json.loads((C/'CAMPAIGN_PROTOCOL.json').read_text())
queue=[dict(method=m,case=c,seed=s) for s in P['seeds'] for c in P['cases'] for m in P['methods']];active=[];terminal=[]
def save(path,obj):
 p=C/path;t=p.with_suffix(p.suffix+'.part');t.write_text(json.dumps(obj,indent=2));t.replace(p)
def finish(item,reason=None):
 proc=item['p'];proc.wait();item['log'].close();folder=item['folder'];out={k:item[k] for k in ['identity','method','case','seed','command']};out.update(returncode=proc.returncode,termination_reason=reason)
 try:
  result=json.loads((folder/'RESULT.json').read_text()) if (folder/'RESULT.json').exists() else None
  raw=json.loads((folder/'S10_search.json').read_text()) if (folder/'S10_search.json').exists() else {}
  out['result']=result;out['completion']=json.loads((folder/'COMPLETION.json').read_text()) if (folder/'COMPLETION.json').exists() else None
  out['sfe']=raw.get('BE_RO_model',{}).get('sfe');out['sfe_retained_candidates']=raw.get('BE_RO_model',{}).get('sfe_retained_candidates',[])
  out['nominal_search_selected']=raw.get('selected') if item['method']=='B1_SFE_fixed_0995' else None
  out['failure']=json.loads((folder/'FAILED.json').read_text()) if (folder/'FAILED.json').exists() else None
  out['whole_seconds']=time.monotonic()-item['started'];spec=P['methods'][item['method']]
  out['valid']=bool(proc.returncode==0 and reason is None and out['whole_seconds']<=600 and out['completion'] and result and result.get('status')=='completed')
  if out['valid']:
   cert=result['certificate'];out['valid']=int(cert['lower_numerator'])*spec['output_den']>=int(cert['denominator'])*spec['output_num'] and not result['lss_called']
  if reason is None and not out['valid'] and out['failure'] is None:out['failure']=dict(error='No complete in-budget certified result')
 except Exception as e:out.update(valid=False,error=type(e).__name__+': '+str(e),whole_seconds=time.monotonic()-item['started'])
 save('outcomes/'+item['identity']+'.json',out);terminal.append(out);print('FINISHED',item['identity'],out['valid'],round(out.get('whole_seconds',0),3),flush=True)
while queue or active:
 for item in list(active):
  if item['p'].poll() is not None:finish(item);active.remove(item)
  elif time.monotonic()-item['started']>=599:
   os.killpg(item['p'].pid,signal.SIGKILL);finish(item,'600s_full_wall_guard');active.remove(item)
 disk_ok=shutil.disk_usage(C).free>=3*2**30
 while queue and len(active)<P['max_parallel'] and disk_ok:
  task=queue.pop(0);m=task['method'];case=task['case'];s=task['seed'];spec=P['methods'][m];identity=m+'_case%02d_seed%d'%(case['index'],s);folder=C/'runs'/identity
  cmd=[spec['binary'],'--instance',str(H/'final_benchmarks'/case['instance']),'--capacity',str(case['tmax']),'--seed',str(s),'--rep',str(s-960000),'--out',str(folder),'--seconds','600','--search-flow','be_ro_pure','--local-phases','none','--manifest',str(H/'final_benchmarks/BENCHMARK_MANIFEST.json')]+spec['extra']
  started=time.monotonic();env=dict(os.environ,CCMCKP_LAUNCH_MONOTONIC=str(started),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1');log=(C/'logs'/(identity+'.log')).open('xb')
  proc=subprocess.Popen(cmd,cwd=H/'source',env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  active.append(dict(task,identity=identity,folder=folder,command=cmd,started=started,p=proc,log=log));print('STARTED',identity,proc.pid,flush=True)
 summary={m:dict(terminal=sum(x['method']==m for x in terminal),certified=sum(x['method']==m and x['valid'] for x in terminal)) for m in P['methods']}
 save('STATE.json',dict(registered=P['registered'],pending=len(queue),running=[dict(identity=x['identity'],pid=x['p'].pid,elapsed=time.monotonic()-x['started']) for x in active],terminal=len(terminal),summary=summary,disk_free_gb=shutil.disk_usage(C).free/2**30,load=os.getloadavg(),blocked_disk=not disk_ok))
 if queue and not active and not disk_ok:raise RuntimeError('3GB disk reserve; task paused without removing files')
 if queue or active:time.sleep(1)
save('FINAL_RESULTS.json',dict(status='COMPLETED',registered=P['registered'],terminal=len(terminal),summary=summary));print('ALL_TERMINAL',len(terminal),flush=True)
'''
(C/'controller.py').write_text(controller)
with (C/'controller.log').open('xb') as log:proc=subprocess.Popen(['python3','-u',str(C/'controller.py')],cwd=C,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
print(json.dumps(dict(controller_pid=proc.pid,registered=p['registered'],max_parallel=p['max_parallel'],root=str(C))))
