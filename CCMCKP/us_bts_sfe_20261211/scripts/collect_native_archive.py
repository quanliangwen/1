from pathlib import Path
import subprocess,sys,json,base64,hashlib
W=Path(__file__).resolve().parents[1]
code='''from pathlib import Path
import json,tarfile,base64,hashlib,io
H=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/us_bts_sfe_20261211');C=H/'campaign_final_30seeds'
assert json.loads((C/'FINAL_RESULTS.json').read_text())['terminal']==480
buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w:gz',compresslevel=6) as t:
 t.add(str(C),arcname='campaign_final_30seeds')
 for name in ['BUILD_VERIFIED.json','REGRESSION_VERIFIED.json','BUILD.log']:
  t.add(str(H/name),arcname=name)
b=buf.getvalue();print(json.dumps(dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),base64=base64.b64encode(b).decode())))
'''
p=W/'scripts/_native_archive_remote.py';p.write_text(code,encoding='utf-8',newline='\n')
r=subprocess.run([sys.executable,'-X','utf8',str(W/'scripts/remote.py'),str(p)],capture_output=True,check=True,timeout=1200)
j=json.loads(r.stdout);b=base64.b64decode(j.pop('base64'));assert len(b)==j['bytes'] and hashlib.sha256(b).hexdigest()==j['sha256']
name='B1_SFE_30seeds_native_campaign.tar.gz';(W/name).write_bytes(b);j.update(status='PASS_SSH_SHA256',name=name)
(W/'metadata/NATIVE_ARCHIVE_VERIFIED.json').write_text(json.dumps(j,indent=2),encoding='utf-8',newline='\n');print(json.dumps(j),flush=True)
