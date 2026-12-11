from pathlib import Path
import io,tarfile,base64,hashlib,json,subprocess,sys
W=Path(__file__).resolve().parents[1];buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w:gz') as t:
 t.add(W/'solver_source',arcname='source');t.add(W/'metadata/PROTOCOL_FROZEN.json',arcname='PROTOCOL_FROZEN.json')
b=buf.getvalue();h=hashlib.sha256(b).hexdigest()
code='''from pathlib import Path
import json,base64,tarfile,hashlib,io,subprocess,os,shutil
H=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/us_bts_sfe_20261211');H.mkdir(exist_ok=True)
b=base64.b64decode(%r);assert hashlib.sha256(b).hexdigest()==%r
with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as t:
 for m in t.getmembers():
  p=(H/m.name).resolve();assert H==p or H in p.parents;assert not m.issym() and not m.islnk()
 t.extractall(str(H))
if not (H/'final_benchmarks').exists():shutil.copytree('/home/junhao/quan/parallel_test_solver/CCMKCP/work/us_bts_official_products_20261210/benchmarks',str(H/'final_benchmarks'))
cmd=['cmake','-S',str(H/'source'),'-B',str(H/'build'),'-DCMAKE_BUILD_TYPE=Release','-DS10_GUROBI_INCLUDE=/home/junhao/quan/parallel_test_solver/CCMKCP/work/egs_oa_validation_20261123/validation_deps','-DS10_GUROBI_LIBRARY=/home/junhao/.local/lib/python3.8/site-packages/gurobipy/.libs/libgurobi110.so']
with (H/'BUILD.log').open('w') as log:
 for c in [cmd,['cmake','--build',str(H/'build'),'--target','ccmckp_s10','-j','4'],['c++','-std=c++17','-I'+str(H/'source'),str(H/'source/tests/probability_target_test.cpp'),'-lgmpxx','-lgmp','-o',str(H/'probability_target_test')]]:
  r=subprocess.run(c,stdout=log,stderr=subprocess.STDOUT);log.flush()
  if r.returncode:print((H/'BUILD.log').read_text()[-8000:]);raise SystemExit(r.returncode)
r=subprocess.run([str(H/'probability_target_test')],capture_output=True,text=True);assert r.returncode==0;rcheck=r.stdout
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
meta=dict(status='PASS_BUILD_AND_BOUNDARIES',transfer_sha256=%r,binary_sha256=sha(H/'build/ccmckp_s10'),test_stdout=rcheck,source_sha256={str(p.relative_to(H/'source')):sha(p) for p in (H/'source').rglob('*') if p.is_file()})
(H/'BUILD_VERIFIED.json').write_text(json.dumps(meta,indent=2));print(json.dumps(meta))
'''%(base64.b64encode(b).decode(),h,h)
p=W/'scripts/_deploy_build_remote.py';p.write_text(code,encoding='utf-8',newline='\n')
r=subprocess.run([sys.executable,'-X','utf8',str(W/'scripts/remote.py'),str(p)],capture_output=True,timeout=1200)
(W/'metadata/BUILD_EXECUTION.log').write_bytes(r.stdout+r.stderr)
if r.returncode:print(r.stdout.decode('utf-8',errors='replace')[-8000:]);raise SystemExit(r.returncode)
j=json.loads(r.stdout);(W/'metadata/BUILD_VERIFIED.json').write_text(json.dumps(j,indent=2),encoding='utf-8',newline='\n')
print('BUILD',j['status'],j['test_stdout'],j['binary_sha256'])
