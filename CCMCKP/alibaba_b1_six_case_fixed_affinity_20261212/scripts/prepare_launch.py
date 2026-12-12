from pathlib import Path
import subprocess,json,shutil,hashlib
W=Path(__file__).resolve().parent
OLD=W.parent/'alibaba_b1_lattice_fix_20261212_work'
R='/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_b1_six_case_fixed_affinity_20261212'
OR='/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_b1_lattice_fix_20261212'
HOST='junhao@10.112.162.60'
assert not (W/'LAUNCH.json').exists()
s=(OLD/'controller.py').read_text()
s=s.replace("identity='%s_r%02d'%(arm,rep)","identity='i%02d_%s_r%02d'%(pair['case']['index'],arm,rep)")
s=s.replace("P['case']['instance']","pair['case']['instance']").replace("'--capacity','479'","'--capacity',str(pair['case']['tmax'])").replace("case=P['case']","case=pair['case']")
s=s.replace("for pair in pairs:active[pair['rep']]=launch(pair)\n while active:","pending=list(P['cases']);allpairs=[]\n while active or pending:\n  if not active:\n   current=pending.pop(0);pairs=[dict(x,position=0,case=current) for x in P['pairs']];allpairs.extend(pairs)\n   for pair in pairs:active[pair['rep']]=launch(pair)")
s=s.replace('registered=60','registered=300').replace('len(done)==60','len(done)==300').replace('search_completed=60','search_completed=300')
s=s.replace("identity='%s_r%02d'%(arm,pair['rep'])","identity='i%02d_%s_r%02d'%(pair['case']['index'],arm,pair['rep'])")
s=s.replace('ex.submit(audit_pair,p) for p in pairs','ex.submit(audit_pair,p) for p in allpairs')
# Each audit task is a pair. A barrier between cases keeps the same thirty CPUs
# from being used concurrently by audit pairs of different cases.
s=s.replace('with ThreadPoolExecutor(max_workers=30) as ex:\n  futures=[ex.submit(audit_pair,p) for p in allpairs]', 'with ThreadPoolExecutor(max_workers=30) as ex:\n  batches=[[p for p in allpairs if p[\'case\'][\'index\']==c[\'index\']] for c in P[\'cases\']]\n  futures=[ex.submit(audit_pair,p) for p in batches.pop(0)]')
s=s.replace('while futures:\n   for f', 'while futures or batches:\n   if not futures:futures=[ex.submit(audit_pair,p) for p in batches.pop(0)]\n   for f')
compile(s,'controller.py','exec');(W/'controller.py').write_text(s,encoding='utf-8')
code=r'''
from pathlib import Path
import shutil,json,hashlib,subprocess,os
H=Path('__R__');O=Path('__OR__');B=H.parent.parent;A=B/'work/alibaba_plan2_b1_oos_20261212'
assert not H.exists(),'New task root must not exist'
assert json.loads((O/'campaign/FINAL.json').read_text())['terminal']==60
H.mkdir();(H/'build').mkdir();(H/'inputs').mkdir()
op=json.loads((O/'campaign/PROTOCOL.json').read_text());ap=json.loads((A/'campaign/PROTOCOL.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for n,h in op['source_pins'].items():
 p=O/n;assert sha(p)==h,n;q=H/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
cases=[c for c in ap['cases'] if c['index']<=5];assert len(cases)==5
man={}
for name in sorted({c['instance'] for c in cases}):
 dest=H/'inputs'/name;dest.mkdir();pins={}
 for p in (A/'inputs'/name).iterdir():
  if p.is_file():
   h=ap['input_pins'][p.relative_to(B).as_posix()];assert sha(p)==h;shutil.copy2(p,dest/p.name);assert sha(dest/p.name)==h;pins[p.name]=h
 man[name]=pins
(H/'inputs/CASES.json').write_text(json.dumps(cases,indent=2)+'\n')
(H/'inputs/BENCHMARK_MANIFEST.json').write_text(json.dumps(man,indent=2)+'\n')
assert [c['tmax'] for c in cases]==[59,80,135,209,355]
assert shutil.disk_usage(H).free>12*2**30
mem=int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')))*1024
assert mem>98*2**30,mem
assert set(x['cpu'] for x in op['pairs'])<=os.sched_getaffinity(0)
print(json.dumps(dict(status='PREPARED',cases=cases,input_file_count=sum(len(v) for v in man.values()),available_GiB=mem/2**30,loadavg=Path('/proc/loadavg').read_text().strip(),binary_sha256=op['binary_sha256'])),flush=True)
'''.replace('__R__',R).replace('__OR__',OR)
r=subprocess.run(['ssh','-o','BatchMode=yes',HOST,'python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=90)
(W/'PREPARE_LOG.txt').write_text(r.stdout+r.stderr,encoding='utf-8');assert r.returncode==0,(r.stdout,r.stderr);print(r.stdout,flush=True)
subprocess.run(['scp','-q',str(W/'controller.py'),HOST+':'+R+'/controller.py'],check=True)
code=r'''
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,subprocess,os
H=Path('__R__');O=Path('__OR__');C=H/'campaign';assert not C.exists()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
P=json.loads((O/'campaign/PROTOCOL.json').read_text());P.pop('case')
P.update(schema='B1_five_remaining_cases_fixed_affinity_paired_AB_v1',created_utc=datetime.now(timezone.utc).isoformat(),registered_runs=300,cases=json.loads((H/'inputs/CASES.json').read_text()),case_order=[1,2,3,4,5],case_batches_sequential=True,reused_case6_protocol_sha256=sha(O/'campaign/PROTOCOL.json'),reused_case6_final_sha256=sha(O/'campaign/FINAL.json'),historical_baseline='Earlier six-case historical original runs are separately labelled; main comparison uses fixed-affinity paired original controls for all six cases. Case6 reused without rerun.')
for n,h in list(P['source_pins'].items()):
 if n!='controller.py':assert sha(H/n)==h,n
P['source_pins']['controller.py']=sha(H/'controller.py')
P['input_pins']={p.relative_to(H).as_posix():sha(p) for p in (H/'inputs').rglob('*') if p.is_file()}
C.mkdir()
for name in ['runs','archives','clocks','logs','outcomes']:(C/name).mkdir()
(C/'PROTOCOL.json').write_text(json.dumps(P,ensure_ascii=False,indent=2)+'\n')
with (C/'controller.log').open('xb') as log:
 p=subprocess.Popen(['python3','-u',str(H/'controller.py')],cwd=H,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1'),start_new_session=True)
print(json.dumps(dict(status='LAUNCHED',pid=p.pid,registered_runs=300,repaired_runs=150,matched_original_runs=150,protocol_sha256=sha(C/'PROTOCOL.json'),cpus=[x['cpu'] for x in P['pairs']],resource_scope=P['resource_scope'])),flush=True)
'''.replace('__R__',R).replace('__OR__',OR)
r=subprocess.run(['ssh','-o','BatchMode=yes',HOST,'python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=90)
(W/'LAUNCH_LOG.txt').write_text(r.stdout+r.stderr,encoding='utf-8');assert r.returncode==0,(r.stdout,r.stderr);(W/'LAUNCH.json').write_text(r.stdout,encoding='utf-8');print(r.stdout,flush=True)
subprocess.run(['scp','-q',HOST+':'+R+'/campaign/PROTOCOL.json',str(W/'PROTOCOL.json')],check=True)
