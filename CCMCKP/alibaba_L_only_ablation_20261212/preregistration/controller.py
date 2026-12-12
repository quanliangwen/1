from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
import os,sys,json,time,signal,subprocess,threading,hashlib,statistics,fcntl
H=Path(__file__).resolve().parent;C=H/'campaign';sys.path.insert(0,str(H/'readers'))
from record_store import archive_run
P=json.loads((C/'PROTOCOL.json').read_text());PB=(C/'PROTOCOL.json').read_bytes();INPUTS=json.loads((H/'TRAINING_FILE_SHA256.json').read_text());REGISTRY=json.loads((H/'RUN_REGISTRY.json').read_text());JOBS={(r['case']['base_case_index'],r['rep'],r['case']['L']):r for r in REGISTRY}
lock=(C/'CONTROLLER.lock').open('a+');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);os.sched_setaffinity(0,{P['controller_cpu']});assert not (C/'LAUNCH.json').exists(),'No duplicate launch'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,z):
 q=p.with_suffix(p.suffix+'.tmp');q.write_text(json.dumps(z,separators=(',',':'))+'\n');q.replace(p)
def utc():return datetime.now(timezone.utc).isoformat()
def freeze():
 assert (C/'PROTOCOL.json').read_bytes()==PB
 for n,h in P['source_pins'].items():assert sha(H/n)==h,n
 assert sha(H/'TRAINING_FILE_SHA256.json')==P['inventory_sha256']
 for n,h in INPUTS.items():assert sha(H/n)==h,n
def cpustats():
 out={}
 for line in Path('/proc/stat').read_text().splitlines():
  x=line.split()
  if x and x[0].startswith('cpu') and x[0]!='cpu':
   v=list(map(int,x[1:]));out[int(x[0][3:])]=(sum(v[:8]),v[3]+v[4])
 return out
def available():return int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')))*1024
def children(pid):
 out=[];pending=[pid];seen=set()
 while pending:
  x=pending.pop()
  if x in seen:continue
  seen.add(x)
  try:
   text=Path('/proc/%d/status'%x).read_text();out.append((x,text));pending.extend(map(int,Path('/proc/%d/task/%d/children'%(x,x)).read_text().split()))
  except OSError:pass
 return out
def wait(item):
 while True:
  try:_,status,r=os.wait4(item['p'].pid,0);break
  except InterruptedError:continue
 code=os.WEXITSTATUS(status) if os.WIFEXITED(status) else -os.WTERMSIG(status)
 item['p'].returncode=code;item['rc']=code;item['usage']=dict(user_seconds=r.ru_utime,system_seconds=r.ru_stime,max_rss_KiB=r.ru_maxrss);item['end']=time.monotonic()
stop=False
def stopping(sig,frame):
 global stop
 stop=True
signal.signal(signal.SIGTERM,stopping);signal.signal(signal.SIGINT,stopping)
def kill(item,reason):
 if not item.get('reason'):
  item['reason']=reason
  try:os.killpg(item['p'].pid,signal.SIGKILL)
  except ProcessLookupError:pass

def launch(pair):
 L=pair['order'][pair['position']];rep=pair['rep'];job=JOBS[pair['base'],rep,L];c=job['case'];identity=job['identity'];cpu=pair['cpu'];seed=960000+rep
 start=time.monotonic();log=(C/'logs'/(identity+'.log')).open('xb')
 cmd=['prlimit','--as='+str(P['address_space_limit_bytes']),'taskset','-c',str(cpu),str(H/'build/deadline_supervisor'),'--started',str(start),'--limit','600','--clock',str(C/'clocks'/(identity+'.json')),'--',str(H/'build/ccmckp_s10'),'--instance',str(H/'inputs'/c['instance']),'--capacity',str(c['tmax']),'--seed',str(seed),'--out',str(C/'runs'/identity),'--seconds','600','--rep',str(rep),'--search-flow','be_ro_pure','--local-phases','none','--cases',str(H/'inputs/CASES.json'),'--manifest',str(H/'input_manifests'/('draw%02d.json'%rep))]
 item=dict(identity=identity,rep=rep,seed=seed,cpu=cpu,start=start,started_utc=utc(),log=log,peak_rss_bytes=0,affinity_violations=[],case=c)
 item['p']=subprocess.Popen(cmd,cwd=H/'inputs',stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,close_fds=True,start_new_session=True,env=dict(os.environ,CCMCKP_LAUNCH_MONOTONIC=str(start),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1'))
 threading.Thread(target=wait,args=(item,),daemon=True).start();return item
freeze();write(C/'LAUNCH.json',dict(pid=os.getpid(),utc=utc(),protocol_sha256=sha(C/'PROTOCOL.json')))
active={};done=[];pending=list(range(1,7));last_sample=0.;last_state=0.;oldcpu=cpustats();telemetry=(C/'RESOURCE_TELEMETRY.jsonl').open('x')
try:
 while active or pending:
  if not active:
   base=pending.pop(0);pairs=[dict(rep=i+1,cpu=cpu,position=0,base=base,order=P['L_order'][str(i+1)]) for i,cpu in enumerate(P['cpus'])]
   for pair in pairs:active[pair['rep']]=launch(pair)
  now=time.monotonic()
  if now-last_sample>=2:
   cp=cpustats();busy={str(i):1-(cp[i][1]-oldcpu[i][1])/max(1,cp[i][0]-oldcpu[i][0]) for i in P['monitored_cpus']};oldcpu=cp;rss_sum=0
   for item in active.values():
    rss=0
    for pid,status in children(item['p'].pid):
     rss+=int(next((l.split()[1] for l in status.splitlines() if l.startswith('VmRSS:')),'0'))*1024
     for task in Path('/proc/%d/task'%pid).glob('*'):
      try:
       allowed=next(l.split(':',1)[1].strip() for l in (task/'status').read_text().splitlines() if l.startswith('Cpus_allowed_list:'))
       if allowed!=str(item['cpu']):item['affinity_violations'].append(dict(pid=pid,tid=task.name,allowed=allowed,utc=utc()))
      except (OSError,StopIteration):pass
    item['peak_rss_bytes']=max(item['peak_rss_bytes'],rss);rss_sum+=rss
    if rss>P['rss_guard_bytes']:kill(item,'RSS_guard')
    if item['affinity_violations']:kill(item,'affinity_drift')
   telemetry.write(json.dumps(dict(utc=utc(),monotonic=now,loadavg=Path('/proc/loadavg').read_text().strip(),available_bytes=available(),own_tree_RSS_upper_bound=rss_sum,cpu_busy=busy,active=[dict(identity=x['identity'],cpu=x['cpu']) for x in active.values()]),separators=(',',':'))+'\n');telemetry.flush();last_sample=now
   if available()<3*2**30:
    for item in active.values():kill(item,'system_memory_guard')
  for rep,item in list(active.items()):
   if time.monotonic()-item['start']>602 and 'end' not in item:kill(item,'supervisor_stalled')
   if stop:kill(item,'manual_stop')
   if 'end' not in item:continue
   item['log'].close();identity=item['identity'];clockpath=C/'clocks'/(identity+'.json');clock=json.loads(clockpath.read_text()) if clockpath.exists() else None;run=C/'runs'/identity
   files={p.relative_to(run).as_posix():dict(sha256=sha(p),bytes=p.stat().st_size) for p in run.rglob('*') if p.is_file()}
   o={k:item[k] for k in ['identity','rep','seed','cpu','started_utc','peak_rss_bytes','affinity_violations','case','rc','usage']};o.update(whole_seconds=item['end']-item['start'],ended_utc=utc(),native_clock=clock,termination_reason=item.get('reason'),output_files=files)
   if files:o['storage']=archive_run(C,run,identity,files)
   write(C/'outcomes'/(identity+'.json'),o);done.append(o);del active[rep];pair=pairs[rep-1];pair['position']+=1
   if pair['position']<4 and not stop:active[rep]=launch(pair)
  if now-last_state>=10:
   write(C/'STATE.json',dict(phase='search',completed=len(done),registered=720,active=len(active),base_case=base,per_L={str(L):sum(r['case']['L']==L for r in done) for L in [500,1000,1500,1800]},available_GiB=available()/2**30,utc=utc()));last_state=now
  time.sleep(.1)
 assert len(done)==720 and not stop,'Incomplete fixed registry'
 freeze();write(C/'SEARCH_SEALED.json',dict(utc=utc(),registered=720,future_data_accessed=False,outcomes={r['identity']:sha(C/'outcomes'/(r['identity']+'.json')) for r in done},archives={r['identity']:r.get('storage',{}).get('sha256') for r in done}))
 def audit_sequence(rep):
  rows=[];cpu=P['cpus'][rep-1]
  for base in range(1,7):
   for L in P['L_order'][str(rep)]:
    identity=JOBS[base,rep,L]['identity'];path=C/'outcomes'/(identity+'.json');o=json.loads(path.read_text())
    q=subprocess.run(['taskset','-c',str(cpu),'nice','-n','10','python3',str(H/'audit_repaired.py'),str(path),str(C),str(C/'clocks'/(identity+'.json'))],capture_output=True,text=True,env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1'))
    a=json.loads(q.stdout) if q.returncode==0 else dict(valid=False,errors=['audit_process:'+q.stderr[-2000:]]);o['audit']=a;write(path,o);rows.append(o)
  return rows
 audited=[]
 with ThreadPoolExecutor(max_workers=30) as ex:
  futures=[ex.submit(audit_sequence,r) for r in range(1,31)]
  while futures:
   for f in list(futures):
    if f.done():audited.extend(f.result());futures.remove(f)
   # Individual outcomes are written immediately by each audit sequence.
   if time.monotonic()-last_state>=10:
    rr=[json.loads(p.read_text()) for p in (C/'outcomes').glob('*.json')];aa=[r for r in rr if 'audit' in r];write(C/'STATE.json',dict(phase='audit',search_completed=720,audited=len(aa),valid=sum(r['audit']['valid'] for r in aa),remaining_CPU_sequences=len(futures),utc=utc()));last_state=time.monotonic()
   if futures:time.sleep(5)
 freeze();groups=[]
 for base in range(1,7):
  for L in [500,1000,1500,1800]:
   rr=[r for r in audited if r['case']['base_case_index']==base and r['case']['L']==L];assert len(rr)==30;gg=[r for r in rr if r['audit']['valid']];groups.append(dict(base=base,L=L,registered=30,valid=len(gg),mean_seconds=statistics.mean(r['whole_seconds'] for r in rr),errors=[dict(identity=r['identity'],errors=r['audit']['errors']) for r in rr if r['audit']['errors']]))
 result=dict(status='ALL_720_REGISTERED_RUNS_TERMINAL',registered=720,terminal=len(audited),groups=groups,source_and_input_freeze=True,protocol_sha256=sha(C/'PROTOCOL.json'),affinity_violations=sum(len(r['affinity_violations']) for r in audited),over_600_count=sum(r['whole_seconds']>600 for r in audited),future_data_accessed=False,utc=utc());write(C/'FINAL.json',result);write(C/'STATE.json',dict(result,phase='terminal'))
except Exception as e:
 for item in active.values():kill(item,'controller_exception')
 write(C/'CONTROLLER_FAILURE.json',dict(error=repr(e),utc=utc()));raise
finally:telemetry.close()
