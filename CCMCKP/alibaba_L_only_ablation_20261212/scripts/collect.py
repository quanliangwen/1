from pathlib import Path,PurePosixPath
import subprocess,json,time,tarfile
W=Path(__file__).resolve().parent;HOST='junhao@10.112.162.60';R='/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_L_only_ablation_20261212';assert not (W/'campaign').exists()
status="from pathlib import Path; import json; C=Path('"+R+"/campaign'); p=C/'FINAL.json'; e=C/'CONTROLLER_FAILURE.json'; print(json.dumps({'final':json.loads(p.read_text()) if p.exists() else None,'error':json.loads(e.read_text()) if e.exists() else None}))"
while True:
 q=subprocess.run(['ssh','-o','BatchMode=yes',HOST,'python3 -'],input=status,capture_output=True,text=True,encoding='utf-8',timeout=30)
 if q.returncode:print('STATUS_RETRY',q.stderr[-100:],flush=True);time.sleep(20);continue
 z=json.loads(q.stdout);assert not z['error'],z['error']
 if z['final']:break
 time.sleep(20)
assert z['final']['registered']==z['final']['terminal']==720;print('ALL_720_TERMINAL_COLLECTING',flush=True)
code=r'''
from pathlib import Path
import json,tarfile,sys,hashlib
H=Path('__R__');C=H/'campaign';P=json.loads((C/'PROTOCOL.json').read_text());assert json.loads((C/'FINAL.json').read_text())['terminal']==720
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|',dereference=True) as t:
 for p in sorted(C.rglob('*')):
  if p.is_file() and 'runs' not in p.relative_to(C).parts:t.add(p,arcname='campaign/'+p.relative_to(C).as_posix(),recursive=False)
 for n,h in P['source_pins'].items():
  p=H/n;assert hashlib.sha256(p.read_bytes()).hexdigest()==h,n;t.add(p,arcname='implementation/'+n,recursive=False)
'''.replace('__R__',R)
with (W/'server_records.tar').open('xb') as out:q=subprocess.run(['ssh','-o','BatchMode=yes',HOST,'python3 -'],input=code.encode(),stdout=out,stderr=subprocess.PIPE,timeout=900)
assert q.returncode==0,q.stderr.decode()[-2000:]
with tarfile.open(W/'server_records.tar') as t:
 for m in t:
  p=PurePosixPath(m.name);assert m.isfile() and not p.is_absolute() and '..' not in p.parts
 t.extractall(W)
print('COLLECTED', (W/'server_records.tar').stat().st_size,flush=True)
