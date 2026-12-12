"""Unique offline scheduler. No retries, historical solutions or shared evaluation cache."""
from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'readers'))
from record_store import archive_run
import fcntl,hashlib,json,os,signal,subprocess,threading,time,shutil,statistics

H=Path(__file__).resolve().parent;C=Path(os.environ['CUSTOM_CAMPAIGN']).resolve();B=Path('/home/junhao/quan/parallel_test_solver/CCMKCP')
assert B in H.parents and H in C.parents
P=json.loads((C/'PROTOCOL.json').read_text());PB=(C/'PROTOCOL.json').read_bytes()
def utc():return datetime.now(timezone.utc).isoformat()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):
 t=p.with_suffix(p.suffix+'.tmp')
 with t.open('w') as f:json.dump(x,f,separators=(',',':'));f.flush();os.fsync(f.fileno())
 t.replace(p)
def freeze():
 for n,h in json.loads((C/'RECOVERY_ADDENDUM.json').read_text())['new_source_pins'].items():assert sha(H/n)==h,n
 assert (C/'PROTOCOL.json').read_bytes()==PB
 for n,h in P['source_pins'].items():assert sha(H/n)==h,n
 for n,h in P['input_pins'].items():assert sha(B/n)==h,n
def available():return int(next(x.split()[1] for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith('MemAvailable:')))*1024
def rss(pid):
 todo=[pid];seen=set();total=0
 while todo:
  x=todo.pop()
  if x in seen:continue
  seen.add(x)
  try:
   total+=int(next(s.split()[1] for s in Path('/proc/%d/status'%x).read_text().splitlines() if s.startswith('VmRSS:')))*1024
   todo.extend(map(int,Path('/proc/%d/task/%d/children'%(x,x)).read_text().split()))
  except (OSError,StopIteration):pass
 return total
lock=(C/'CONTROLLER.lock').open('a+');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
assert (C/'LAUNCH.json').exists() and (C/'RECOVERY_READY.json').exists()
assert not (C/'RECOVERY_LAUNCH.json').exists(),'Duplicate recovery launch forbidden'
freeze();write(C/'RECOVERY_LAUNCH.json',{'pid':os.getpid(),'utc':utc(),'protocol_sha256':sha(C/'PROTOCOL.json'),'offline':True,'max_workers':P['max_workers']})
tasks=[{'case':c,'rep':r,'seed':P['seed_base']+r,'identity':'i%02d_r%02d'%(c['index'],r)} for r in range(1,P['repetitions']+1) for c in P['cases']]
outcomes=[json.loads(p.read_text()) for p in sorted((C/'outcomes').glob('*.json'))]
assert len(outcomes)==6 and all(r.get('audit',{}).get('valid') or r.get('audit',{}).get('scientific_failure') for r in outcomes)
completed_ids={r['identity'] for r in outcomes};tasks=[t for t in tasks if t['identity'] not in completed_ids]
active={};pending_audits={};stop=False;gate=P.get('first_wave_runs',0)==0;failure=None;peak=0;last_state=0.;resource_events=[]
executor=ThreadPoolExecutor(max_workers=64)
def stopping(sig,frame):
 global stop
 stop=True
signal.signal(signal.SIGTERM,stopping);signal.signal(signal.SIGINT,stopping)
def wait(item):
 item['rc']=item['p'].wait();item['end']=time.monotonic()
def kill(item,reason):
 if not item.get('reason'):
  item['reason']=reason
  try:os.kill(item['p'].pid,signal.SIGTERM)
  except ProcessLookupError:pass
  item['kill_at']=time.monotonic()
def read_audit(record):
 try:
  record_path=C/'outcomes'/(record['identity']+'.json')
  p=subprocess.run(['nice','-n','10','python3',str(H/'audit_cost_roundoff_fix.py'),str(record_path),str(C),str(C/'clocks'/(record['identity']+'.json'))],
   stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  if p.returncode:return {'valid':False,'errors':['audit_process_failed:'+p.stderr[-1000:]],'cost':None}
  return json.loads(p.stdout)
 except Exception as e:return {'valid':False,'errors':['audit_exception:'+repr(e)],'cost':None}

try:
 while tasks or active or pending_audits:
  for identity,item in list(active.items()):
   resident=rss(item['p'].pid);item['peak_rss_bytes']=max(item['peak_rss_bytes'],resident)
   if resident>P['single_rss_limit_bytes']:kill(item,'single_rss_limit')
   if 'end' not in item and time.monotonic()-item['start']>=602.:kill(item,'supervisor_stalled')
   if item.get('kill_at') and 'end' not in item and time.monotonic()-item['kill_at']>.3:
    try:os.killpg(item['p'].pid,signal.SIGKILL)
    except ProcessLookupError:pass
   if 'end' in item:
    item['log'].close();record={k:item[k] for k in ['identity','case','rep','seed','started_utc','peak_rss_bytes']}
    clock_path=C/'clocks'/(identity+'.json')
    clock=json.loads(clock_path.read_text()) if clock_path.exists() else None
    record.update(rc=item['rc'],whole_seconds=item['end']-item['start'],
     clock_source='outer_wait_plus_native_crosscheck' if clock else 'missing_native_clock_invalid',
     native_clock=clock,supervisor_wait_observed_seconds=item['end']-item['start'],ended_utc=utc(),termination_reason=item.get('reason'))
    run=C/'runs'/identity
    record['output_files']={p.relative_to(run).as_posix():{'sha256':sha(p),'bytes':p.stat().st_size} for p in run.rglob('*') if p.is_file()}
    if record['output_files']:record['storage']=archive_run(C,run,identity,record['output_files'])
    write(C/'outcomes'/(identity+'.json'),record)
    pending_audits[identity]=(record,executor.submit(read_audit,record));del active[identity]
  for identity,(record,future) in list(pending_audits.items()):
   if future.done():
    record['audit']=future.result();write(C/'outcomes'/(identity+'.json'),record);outcomes.append(record);del pending_audits[identity]
  if not gate and len(outcomes)>=P['first_wave_runs'] and not active and not pending_audits:
   technical=[r for r in outcomes if (r['rc']!=0 and not r['audit'].get('scientific_failure')) or r['termination_reason'] or r['audit']['errors']]
   peak_record=max((r.get('storage',{}).get('bytes',0) for r in outcomes),default=0)
   # Storage only: per-case maxima from the frozen parent byte counts and
   # this fresh first wave. No historic selections/costs enter any worker.
   size_by_case={int(k):v for k,v in P['compressed_bytes_per_case_capacity_reference'].items()}
   for r in outcomes:
    idx=r['case']['index'];size_by_case[idx]=max(size_by_case.get(idx,0),r.get('storage',{}).get('bytes',0),1024*1024)
   required=P['disk_reserve_bytes']+2*sum(size_by_case[t['case']['index']] for t in tasks)
   decision={'utc':utc(),'pass':not technical and shutil.disk_usage(H).free>required,'technical_errors':[r['identity'] for r in technical],
    'peak_record_bytes':peak_record,'casewise_capacity_bytes':size_by_case,'forecast_rule':'twice sum of pending casewise maximum compressed bytes +5GiB reserve','remaining':len(tasks),'required_disk_bytes':required,'fresh_free_disk_bytes':shutil.disk_usage(H).free,'cost_gate':False}
   write(C/'FIRST_WAVE_GATE.json',decision)
   if not decision['pass']:failure='first_wave_technical_or_storage_gate';break
   gate=True
  if stop:
   for item in active.values():kill(item,'manual_stop')
   if not active and not pending_audits:failure='manual_stop';break
  memory=available();total=sum(rss(x['p'].pid) for x in active.values())
  if memory<2*2**30:
   if active:resource_events.append({'utc':utc(),'available':memory,'own_rss':total})
   for item in active.values():kill(item,'system_available_below_2GiB')
  dispatch=P['max_workers']-len(active)
  if not gate:dispatch=min(dispatch,max(0,P['first_wave_runs']-len(outcomes)-len(active)-len(pending_audits)))
  while tasks and dispatch>0 and not stop:
   reserve=sum(max(0,P['worker_reserve_bytes']-rss(x['p'].pid)) for x in active.values())
   if available()<5*2**30+P['worker_reserve_bytes']+reserve or total>P['total_rss_limit_bytes'] or shutil.disk_usage(H).free<P['disk_reserve_bytes']:break
   task=tasks.pop(0);identity=task['identity'];start=time.monotonic();log=(C/'logs'/(identity+'.log')).open('xb')
   command=[str(H/'build/ccmckp_s10'),'--instance',str(H/'inputs'/task['case']['instance']),'--capacity',str(task['case']['tmax']),
    '--seed',str(task['seed']),'--out',str(C/'runs'/identity),'--seconds','600','--rep',str(task['rep']),
    '--search-flow','be_ro_pure','--local-phases','none','--cases',str(H/'inputs/CASES_ALI3D.json'),'--manifest',str(H/'inputs/BENCHMARK_MANIFEST.json')]
   command=[str(H/'build/deadline_supervisor'),'--started',str(start),'--limit','600','--clock',str(C/'clocks'/(identity+'.json')),'--']+command
   item=dict(task,start=start,started_utc=utc(),log=log,peak_rss_bytes=0)
   item['p']=subprocess.Popen(command,cwd=H/'inputs',stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True,
    env=dict(os.environ,CCMCKP_LAUNCH_MONOTONIC=str(start),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1'))
   active[identity]=item;threading.Thread(target=wait,args=(item,),daemon=True).start();dispatch-=1;peak=max(peak,len(active))
  if time.monotonic()-last_state>10:
   write(C/'STATE.json',{'utc':utc(),'pid':os.getpid(),'completed':len(outcomes),'active':len(active),'auditing':len(pending_audits),'pending':len(tasks),
    'valid':sum(r['audit']['valid'] for r in outcomes),'peak_active':peak,'available_GiB':available()/2**30,'disk_free_GiB':shutil.disk_usage(H).free/2**30,
    'active_identities':list(active),'first_wave_passed':gate,'stop_requested':stop});last_state=time.monotonic()
  time.sleep(.1)
except Exception as e:
 failure=repr(e)
 for item in active.values():kill(item,'controller_exception')
 raise
finally:
 executor.shutdown(wait=True)
 write(C/'RESOURCE_EVENTS.json',resource_events)
 if not active:
  freeze();groups=[]
  for c in P['cases']:
   rows=[r for r in outcomes if r['case']['index']==c['index']];good=[r for r in rows if r['audit']['valid']];cost=[r['audit']['cost'] for r in good]
   best=min(cost) if cost else None;hits=[r for r in good if r['audit']['cost']==best];complete=len(good)==P['repetitions']
   groups.append({'case':c,'terminal':len(rows),'valid':len(good),'best':best,'avg':statistics.mean(cost) if complete else None,
    'std_ddof1':statistics.stdev(cost) if complete and len(cost)>1 else None,'best_hits':len(hits),
    'conditional_mean_first_best_seconds':statistics.mean(r['audit']['first_returned_cost_seconds'] for r in hits) if hits else None,
    'whole_mean_seconds':statistics.mean(r['whole_seconds'] for r in rows) if rows else None})
  errors=[{'identity':r['identity'],'errors':r['audit']['errors']} for r in outcomes if r['audit']['errors']]
  final={'utc':utc(),'failure':failure,'terminal':len(outcomes),'registered':P['total_runs'],'valid':sum(r['audit']['valid'] for r in outcomes),'global_errors':errors,'over_600_count':sum(r['whole_seconds']>600 for r in outcomes),'no_exact_CDF_solution_count':sum(not r['audit']['valid'] and not r['audit']['errors'] for r in outcomes),
   'peak_active':peak,'implementation_version':'B1_v2_4_Eval_FFT_CDF_NoSubCap','protocol_sha256':sha(C/'PROTOCOL.json'),'groups':groups,'source_and_input_freeze':True}
  write(C/'FINAL_AUDIT_STATISTICS.json',final);write(C/'STATE.json',dict(final,phase='terminal'))
