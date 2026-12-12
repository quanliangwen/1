from pathlib import Path
import json,subprocess,gzip,base64,hashlib,tarfile
W=Path(__file__).resolve().parent;plan=(W/'CODE_BACKUP_PLAN.json').read_bytes();items=json.loads(plan);payload=base64.b64encode(gzip.compress(plan)).decode()
code=r'''
from pathlib import Path,PurePosixPath
import os,stat,json,gzip,base64,hashlib,tarfile,sys,io,re
R=Path('/home/junhao/quan/parallel_test_solver').resolve();items=json.loads(gzip.decompress(base64.b64decode('__PAYLOAD__')));manifest=[]
assert len(items)>10000
secret=re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)')
for x in items:
 p=R/x['path'];assert R in p.resolve().parents and not p.is_symlink();s=p.lstat();assert s.st_size==x['size'] and s.st_mtime_ns==x['mtime_ns'] and s.st_ino==x['ino'] and s.st_dev==x['dev'] and s.st_mode==x['mode'],x['path']
 b=p.read_bytes();assert not secret.search(b),'Sensitive material detected in '+x['path'];manifest.append(dict(path=x['path'],bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),mode=stat.S_IMODE(s.st_mode)))
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|gz',format=tarfile.PAX_FORMAT,dereference=False) as t:
 for x in items:t.add(R/x['path'],arcname='parallel_test_solver/'+x['path'],recursive=False)
 b=(json.dumps(dict(schema='parallel_test_solver_code_backup_v1',root=str(R),files=manifest),ensure_ascii=True,indent=2)+'\n').encode();i=tarfile.TarInfo('CODE_BACKUP_SHA256.json');i.size=len(b);t.addfile(i,io.BytesIO(b))
'''.replace('__PAYLOAD__',payload)
archive=W/'parallel_test_solver_Code_Algorithms_20261212.tar.gz'
if not archive.exists():
 with archive.open('xb') as out:q=subprocess.run(['ssh','-o','BatchMode=yes','junhao@10.112.162.60','python3 -'],input=code.encode(),stdout=out,stderr=subprocess.PIPE,timeout=600)
 assert q.returncode==0,q.stderr.decode(errors='replace')[-2000:]
with tarfile.open(archive,'r:gz') as t:
 mf=json.loads(t.extractfile('CODE_BACKUP_SHA256.json').read());lookup={x['path']:x for x in mf['files']};assert len(lookup)==len(items)
 for m in t:
  if m.name=='CODE_BACKUP_SHA256.json':continue
  assert m.isfile() and m.name.startswith('parallel_test_solver/');rel=m.name[len('parallel_test_solver/'):];x=lookup.pop(rel);assert m.size==x['bytes'] and hashlib.sha256(t.extractfile(m).read()).hexdigest()==x['sha256']
 assert not lookup
(W/'CODE_BACKUP_SHA256.json').write_text(json.dumps(mf,ensure_ascii=True,indent=2)+'\n',encoding='utf-8')
receipt=dict(status='PASS_ARCHIVE_ALL_SOURCE_BINARY_CONFIG_FILES_HASHED_AND_RECHECKED',files=len(items),archive=archive.name,bytes=archive.stat().st_size,sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),backup_manifest_sha256=hashlib.sha256((W/'CODE_BACKUP_SHA256.json').read_bytes()).hexdigest(),all_original_files_remain_on_server=True)
(W/'CODE_BACKUP_VERIFIED.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt),flush=True)
