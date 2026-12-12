from pathlib import Path,PurePosixPath
import subprocess,tarfile,hashlib
W=Path(__file__).resolve().parent;assert not (W/'campaign').exists()
code=r'''from pathlib import Path
import tarfile,json,sys,hashlib
H=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_b1_six_case_fixed_affinity_20261212');C=H/'campaign';f=json.loads((C/'FINAL.json').read_text());assert f['terminal']==f['registered']==300 and f['source_and_input_freeze']
P=json.loads((C/'PROTOCOL.json').read_text())
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|',dereference=True) as t:
 for p in sorted(C.rglob('*')):
  if p.is_file() and p.relative_to(C).parts[0]!='runs':t.add(p,arcname='campaign/'+p.relative_to(C).as_posix(),recursive=False)
 for n,h in P['source_pins'].items():
  p=H/n;assert hashlib.sha256(p.read_bytes()).hexdigest()==h,n;t.add(p,arcname='implementation/'+n,recursive=False)
 for name in ['lattice_test.cpp','real_lattice_probe.cpp','integration/AUDIT.json','integration/outcome.json','integration/clock.json']:
  t.add(H/name,arcname='validation/'+name,recursive=False)
 for p in sorted((H/'inputs').glob('*.json')):t.add(p,arcname='input_snapshots/'+p.name,recursive=False)
'''
p=W/'server_records.tar'
with p.open('xb') as fp:r=subprocess.run(['ssh','-o','BatchMode=yes','junhao@10.112.162.60','python3 -'],input=code.encode('utf-8'),stdout=fp,stderr=subprocess.PIPE,timeout=600)
assert r.returncode==0,r.stderr.decode()[-2000:]
with tarfile.open(p) as t:
 for m in t:
  q=PurePosixPath(m.name);assert m.isfile() and not q.is_absolute() and '..' not in q.parts
 t.extractall(W)
print('COLLECTED',p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest())
