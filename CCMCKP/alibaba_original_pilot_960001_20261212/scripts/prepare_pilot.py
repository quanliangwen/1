from pathlib import Path
import subprocess,json
W=Path(__file__).resolve().parent;O=W.parent/'alibaba_b1_six_case_fixed_affinity_20261212_work';HOST='junhao@10.112.162.60'
R='/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_original_pilot_960001_20261212'
source=(O/'controller.py').read_text(encoding='utf-8');helpers=source[source.index('def sha('):source.index('def launch(')]
header='''from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
import os,sys,json,time,signal,subprocess,threading,hashlib,statistics,fcntl
H=Path(__file__).resolve().parent;C=H/'campaign';sys.path.insert(0,str(H/'readers'))
from record_store import archive_run
P=json.loads((C/'PROTOCOL.json').read_text());PB=(C/'PROTOCOL.json').read_bytes();lock=(C/'CONTROLLER.lock').open('a+');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
os.sched_setaffinity(0,{P['controller_cpu']})
assert not (C/'LAUNCH.json').exists(),'No duplicate launch'
'''
body=r'''
def launch(c):
 identity='i%02d_r01'%c['index'];cpu=P['case_cpu'][str(c['index'])];seed=960001;start=time.monotonic();log=(C/'logs'/(identity+'.log')).open('xb')
 cmd=['prlimit','--as='+str(P['address_space_limit_bytes']),'taskset','-c',str(cpu),str(H/'build/deadline_supervisor'),'--started',str(start),'--limit','600','--clock',str(C/'clocks'/(identity+'.json')),'--',str(H/'build/ccmckp_original'),'--instance',str(H/'inputs'/c['instance']),'--capacity',str(c['tmax']),'--seed',str(seed),'--out',str(C/'runs'/identity),'--seconds','600','--rep','1','--search-flow','be_ro_pure','--local-phases','none','--cases',str(H/'inputs/CASES.json'),'--manifest',str(H/'inputs/BENCHMARK_MANIFEST.json')]
 item=dict(identity=identity,case=c,rep=1,seed=seed,cpu=cpu,start=start,started_utc=utc(),log=log,peak_rss_bytes=0,affinity_violations=[])
 item['p']=subprocess.Popen(cmd,cwd=H/'inputs',stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,close_fds=True,start_new_session=True,env=dict(os.environ,CCMCKP_LAUNCH_MONOTONIC=str(start),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1'))
 threading.Thread(target=wait,args=(item,),daemon=True).start();return item
freeze();write(C/'LAUNCH.json',dict(pid=os.getpid(),utc=utc(),protocol_sha256=sha(C/'PROTOCOL.json')))
active={c['index']:launch(c) for c in P['cases']};done=[];last_sample=0.;last_state=0.;oldcpu=cpustats();telemetry=(C/'RESOURCE_TELEMETRY.jsonl').open('x')
try:
 while active:
  now=time.monotonic()
  if now-last_sample>=2:
   cp=cpustats();busy={str(i):1-(cp[i][1]-oldcpu[i][1])/max(1,cp[i][0]-oldcpu[i][0]) for i in P['monitored_cpus']};oldcpu=cp;totalrss=0
   for item in active.values():
    rss=0
    for pid,status in children(item['p'].pid):
     rss+=int(next((l.split()[1] for l in status.splitlines() if l.startswith('VmRSS:')),'0'))*1024
     for task in Path('/proc/%d/task'%pid).glob('*'):
      try:
       allowed=next(l.split(':',1)[1].strip() for l in (task/'status').read_text().splitlines() if l.startswith('Cpus_allowed_list:'))
       if allowed!=str(item['cpu']):item['affinity_violations'].append(dict(pid=pid,tid=task.name,allowed=allowed,utc=utc()))
      except (OSError,StopIteration):pass
    item['peak_rss_bytes']=max(item['peak_rss_bytes'],rss);totalrss+=rss
    if rss>P['rss_guard_bytes']:kill(item,'RSS_guard')
    if item['affinity_violations']:kill(item,'affinity_drift')
   telemetry.write(json.dumps(dict(utc=utc(),monotonic=now,loadavg=Path('/proc/loadavg').read_text().strip(),available_bytes=available(),own_tree_RSS_upper_bound=totalrss,cpu_busy=busy,active=[dict(identity=x['identity'],cpu=x['cpu']) for x in active.values()]),separators=(',',':'))+'\n');telemetry.flush();last_sample=now
   if available()<3*2**30:
    for item in active.values():kill(item,'system_memory_guard')
  for ci,item in list(active.items()):
   if time.monotonic()-item['start']>602 and 'end' not in item:kill(item,'supervisor_stalled')
   if stop:kill(item,'manual_stop')
   if 'end' not in item:continue
   item['log'].close();identity=item['identity'];clockpath=C/'clocks'/(identity+'.json');clock=json.loads(clockpath.read_text()) if clockpath.exists() else None;run=C/'runs'/identity
   files={p.relative_to(run).as_posix():dict(sha256=sha(p),bytes=p.stat().st_size) for p in run.rglob('*') if p.is_file()}
   o={k:item[k] for k in ['identity','rep','seed','cpu','case','started_utc','peak_rss_bytes','affinity_violations','rc','usage']};o.update(whole_seconds=item['end']-item['start'],ended_utc=utc(),native_clock=clock,termination_reason=item.get('reason'),output_files=files)
   if files:o['storage']=archive_run(C,run,identity,files)
   write(C/'outcomes'/(identity+'.json'),o);done.append(o);del active[ci]
  if now-last_state>5:write(C/'STATE.json',dict(phase='search',completed=len(done),registered=6,active=len(active),utc=utc()));last_state=now
  time.sleep(.1)
 assert len(done)==6 and not stop
 freeze();write(C/'SEARCH_SEALED.json',dict(registered=6,future_data_accessed=False,utc=utc(),outcomes={r['identity']:sha(C/'outcomes'/(r['identity']+'.json')) for r in done},archives={r['identity']:r.get('storage',{}).get('sha256') for r in done}))
 def audit(o):
  path=C/'outcomes'/(o['identity']+'.json');q=subprocess.run(['taskset','-c',str(o['cpu']),'nice','-n','10','python3',str(H/'audit_original.py'),str(path),str(C),str(C/'clocks'/(o['identity']+'.json'))],capture_output=True,text=True,env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1'))
  o['audit']=json.loads(q.stdout) if q.returncode==0 else dict(valid=False,errors=['audit_process:'+q.stderr[-2000:]]);write(path,o);return o
 audited=[]
 with ThreadPoolExecutor(max_workers=6) as ex:
  futures=[ex.submit(audit,o) for o in done]
  while futures:
   for f in list(futures):
    if f.done():audited.append(f.result());futures.remove(f)
   write(C/'STATE.json',dict(phase='audit',search_completed=6,audited=len(audited),valid=sum(o['audit']['valid'] for o in audited),utc=utc()))
   if futures:time.sleep(5)
 freeze();result=dict(status='ALL_SIX_PILOT_RUNS_TERMINAL',registered=6,terminal=len(audited),valid=sum(o['audit']['valid'] for o in audited),source_and_input_freeze=True,affinity_violations=sum(len(o['affinity_violations']) for o in audited),over_600_count=sum(o['whole_seconds']>600 for o in audited),protocol_sha256=sha(C/'PROTOCOL.json'),future_data_accessed=False,utc=utc())
 write(C/'FINAL.json',result);write(C/'STATE.json',dict(result,phase='terminal'))
except Exception as e:
 for item in active.values():kill(item,'controller_exception')
 write(C/'CONTROLLER_FAILURE.json',dict(error=repr(e),utc=utc()));raise
finally:telemetry.close()
'''
s=header+helpers+body;compile(s,'controller.py','exec');(W/'controller.py').write_text(s,encoding='utf-8')
code=r'''
from pathlib import Path
import shutil,json,hashlib,os
H=Path('__R__');O=H.parent/'alibaba_b1_six_case_fixed_affinity_20261212';assert not H.exists(),'No overwrite or retry'
P=json.loads((O/'campaign/PROTOCOL.json').read_text());H.mkdir();(H/'build').mkdir()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
names=[n for n in P['source_pins'] if n.startswith('readers/')]+['audit_original.py','fast_integer_reader.py']
for n in names:
 assert sha(O/n)==P['source_pins'][n];q=H/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(O/n,q)
for n in ['build/ccmckp_original','build/deadline_supervisor']:
 assert sha(O/n)==P['source_pins'][n];shutil.copy2(O/n,H/n)
assert shutil.disk_usage(H).free>4*2**30
print('PREPARED_NEW_ROOT',flush=True)
'''.replace('__R__',R)
r=subprocess.run(['ssh','-o','BatchMode=yes',HOST,'python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=60);assert r.returncode==0,(r.stdout,r.stderr);print(r.stdout,flush=True)
archive=W.parent/'alibaba_plan2_3d_20261211_work/Alibaba_Plan2_3D_Benchmarks_Only_20261211.tar.gz'
subprocess.run(['scp','-q',str(archive),str(W/'controller.py'),HOST+':'+R+'/'],check=True)
code=r'''
from pathlib import Path
from datetime import datetime,timezone
import os,json,tarfile,hashlib,subprocess
H=Path('__R__');C=H/'campaign';assert not C.exists();sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a=H/'Alibaba_Plan2_3D_Benchmarks_Only_20261211.tar.gz';assert sha(a)=='f4a9cb1f0a783874e03e429a309488cb6d56053d7a123d8bf4061560cb7de3f6'
dest=H/'training_package';dest.mkdir()
with tarfile.open(a) as t:
 for m in t:
  q=(dest/m.name).resolve();assert m.isfile() and os.path.commonpath([str(dest),str(q)])==str(dest) and not any(v in m.name.lower() for v in ['holdout','future_pools'])
 t.extractall(dest)
base=dest/'benchmarks';original_cases=json.loads((base/'CASES_ALI3D.json').read_text());keys=['index','instance','m','N','L','intensity','tmax','strict_event'];cases=[{k:c[k] for k in keys} for c in original_cases];assert [c['tmax'] for c in cases]==[59,80,135,209,355,479]
inp=H/'inputs';inp.mkdir();manifest={}
original_manifest=json.loads((base/'BENCHMARK_MANIFEST.json').read_text())
for name in sorted({c['instance'] for c in cases}):
 d=inp/name;d.mkdir();pins={}
 for p in (base/name).iterdir():
  if p.name in ['cost.txt','node_to_factor.pkl'] or p.name.endswith('_sample.txt'):
   assert sha(p)==original_manifest[name][p.name];os.link(p,d/p.name);pins[p.name]=sha(p)
 manifest[name]=pins
(inp/'CASES.json').write_text(json.dumps(cases,indent=2)+'\n');(inp/'BENCHMARK_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
op=json.loads((H.parent/'alibaba_b1_six_case_fixed_affinity_20261212/campaign/PROTOCOL.json').read_text());cores=[x['cpu'] for x in op['pairs']];cpus=cores[:6];assert set(cpus)<os.sched_getaffinity(0)
mem=int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')))*1024;assert mem>40*2**30
pins={p.relative_to(H).as_posix():sha(p) for p in H.rglob('*') if p.is_file() and not p.relative_to(H).parts[0] in ['inputs','training_package']}
assert sha(H/'build/ccmckp_original')=='a176903559611a552d6a2e60dad33800ac4e5c2b9f0d51942faf43be496eba19'
P=dict(schema='Original_B1_pilot_960001_six_cases_v1',created_utc=datetime.now(timezone.utc).isoformat(),version='B1_v2_4_Eval_FFT_CDF_NoSubCap',seed=960001,registered_runs=6,cases=cases,case_cpu={str(c['index']):cpus[i] for i,c in enumerate(cases)},workers=6,threads=1,controller_cpu=0,monitored_cpus=sorted(cpus+[c+128 for c in cpus]),resource_scope='NON_EXCLUSIVE_FIXED_AFFINITY',address_space_limit_bytes=12*2**30,rss_guard_bytes=6*2**30,wall_limit_seconds=600,search_end_seconds=598,hard_guard_seconds=599,acceptance_threshold='99/100',event='sum<T',lss_called=False,eval_mode='fft_plus_exact_cdf_only',source_pins=pins,input_pins={p.relative_to(H).as_posix():sha(p) for p in inp.rglob('*') if p.is_file()},only_training_archive_transferred=True,training_archive_sha256=sha(a),no_future_observations_on_solver_server=True,audit_overlaps_search=False,all_outputs_sealed_before_future=True,pilot_gate='Review memory/time/certification failures independently of OOS; do not tune by OOS. Additional repetitions require explicit user choice because prior30 exist.',no_external_solutions=True,no_cross_run_cache=True,preflight_available_GiB=mem/2**30,preflight_load=Path('/proc/loadavg').read_text().strip())
C.mkdir()
for n in ['runs','archives','clocks','logs','outcomes']:(C/n).mkdir()
(C/'PROTOCOL.json').write_text(json.dumps(P,indent=2)+'\n')
with (C/'controller.log').open('xb') as log:
 p=subprocess.Popen(['python3','-u',str(H/'controller.py')],cwd=H,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1'),start_new_session=True)
print(json.dumps(dict(status='LAUNCHED',pid=p.pid,seed=960001,registered_runs=6,cpus=cpus,training_archive_bytes=a.stat().st_size,protocol_sha256=sha(C/'PROTOCOL.json'))),flush=True)
'''.replace('__R__',R)
r=subprocess.run(['ssh','-o','BatchMode=yes',HOST,'python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=90);(W/'LAUNCH_LOG.txt').write_text(r.stdout+r.stderr,encoding='utf-8');assert r.returncode==0,(r.stdout,r.stderr);(W/'LAUNCH.json').write_text(r.stdout,encoding='utf-8');print(r.stdout,flush=True)
subprocess.run(['scp','-q',HOST+':'+R+'/campaign/PROTOCOL.json',str(W/'PROTOCOL.json')],check=True)
