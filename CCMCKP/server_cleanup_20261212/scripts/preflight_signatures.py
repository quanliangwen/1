from pathlib import Path
import subprocess,gzip,base64,json
W=Path(__file__).resolve().parent;payload=base64.b64encode(gzip.compress((W/'DELETE_PLAN.json').read_bytes())).decode()
code=r'''
from pathlib import Path
import json,gzip,base64,stat
R=Path('/home/junhao/quan/parallel_test_solver');items=json.loads(gzip.decompress(base64.b64decode('__P__')));bad=[]
for x in items:
 p=R/x['path'];assert R in p.resolve().parents and not p.is_symlink();s=p.stat();assert s.st_ino==x['ino'] and s.st_size==x['size'] and s.st_mtime_ns==x['mtime_ns']
 with p.open('rb') as f:b=f.read(4)
 if b==b'\x7fELF' or b[:2] in [b'#!',b'MZ']:bad.append(x['path'])
print(json.dumps(dict(status='PASS_NO_CODE_OR_EXECUTABLE_SIGNATURE_IN_DELETION_PLAN' if not bad else 'BLOCKED',files=len(items),flagged_paths=bad)))
'''.replace('__P__',payload)
q=subprocess.run(['ssh','-o','BatchMode=yes','junhao@10.112.162.60','python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=180);assert q.returncode==0,q.stderr;z=json.loads(q.stdout);(W/'DELETION_SIGNATURE_PREFLIGHT.json').write_text(json.dumps(z,ensure_ascii=True,indent=2)+'\n');print(json.dumps(z));assert z['status'].startswith('PASS_')
