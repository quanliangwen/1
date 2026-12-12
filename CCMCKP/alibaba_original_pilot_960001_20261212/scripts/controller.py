from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
import os,sys,json,time,signal,subprocess,threading,hashlib,statistics,fcntl
H=Path(__file__).resolve().parent;C=H/'campaign';sys.path.insert(0,str(H/'readers'))
from record_store import archive_run
P=json.loads((C/'PROTOCOL.json').read_text());PB=(C/'PROTOCOL.json').read_bytes();lock=(C/'CONTROLLER.lock').open('a+');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
os.sched_setaffinity(0,{P['controller_cpu']})
assert not (C/'LAUNCH.json').exists(),'No duplicate launch'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,z):
 q=p.with_suffix(p.suffix+'.tmp');q.write_text(json.dumps(z,separators=(',',':'))+'\n');q.replace(p)
def utc():return datetime.now(timezone.utc).isoformat()
def freeze():
 assert (C/'PROTOCOL.json').read_bytes()==PB
 for n,h in P['source_pins'].items():assert sha(H/n)==h,n
 for n,h in P['input_pins'].items():assert sha(H/n)==h,n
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
