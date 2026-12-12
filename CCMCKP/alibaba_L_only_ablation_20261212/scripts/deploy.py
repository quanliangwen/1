from pathlib import Path
import subprocess,json
W=Path(__file__).resolve().parent;HOST='junhao@10.112.162.60';R='/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_L_only_ablation_20261212'
assert not (W/'DEPLOYED.json').exists();F=json.loads((W/'INPUTS_FROZEN.json').read_text())
code=r'''
from pathlib import Path
import json,hashlib,shutil
H=Path('__R__');O=H.parent/'alibaba_b1_lattice_fix_20261212';assert not H.exists(),'No overwrite'
H.mkdir();P=json.loads((O/'campaign/PROTOCOL.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for n,h in P['source_pins'].items():
 if n=='controller.py':continue
 p=O/n;assert sha(p)==h,n;q=H/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
assert sha(H/'build/ccmckp_s10')=='2eafaec77d9aa2374e10efbd9e20097693d970f0ce3df23a961ee0eea5f87f1f'
assert shutil.disk_usage(H).free>15*2**30
print('NEW_SERVER_ROOT_PREPARED',flush=True)
'''.replace('__R__',R)
q=subprocess.run(['ssh','-o','BatchMode=yes',HOST,'python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=90);assert q.returncode==0,(q.stdout,q.stderr);print(q.stdout,flush=True)
subprocess.run(['scp','-q',str(W/F['archive']),str(W/'controller.py'),str(W/'INPUTS_FROZEN.json'),HOST+':'+R+'/'],check=True)
code=r'''
from pathlib import Path
import json,hashlib,tarfile,os,shutil
H=Path('__R__');F=json.loads((H/'INPUTS_FROZEN.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();a=H/F['archive'];assert sha(a)==F['archive_sha256']
with tarfile.open(a) as t:
 for m in t:
  assert (m.isfile() or m.islnk()) and os.path.commonpath([str(H),str((H/m.name).resolve())])==str(H)
  if m.islnk():assert m.linkname.startswith('anchors/') and os.path.commonpath([str(H),str((H/m.linkname).resolve())])==str(H)
 t.extractall(H)
assert sha(H/'TRAINING_FILE_SHA256.json')==F['inventory_sha256'];M=json.loads((H/'TRAINING_FILE_SHA256.json').read_text())
for n,h in M.items():assert sha(H/n)==h,n
assert len(M)==252761
print(json.dumps(dict(status='DEPLOYED_ALL_TRAINING_INPUTS_VERIFIED',files=len(M),training_archive_sha256=F['archive_sha256'],future_transferred=False,free_disk_GiB=shutil.disk_usage(H).free/2**30)),flush=True)
'''.replace('__R__',R)
q=subprocess.run(['ssh','-o','BatchMode=yes',HOST,'python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=300);(W/'DEPLOY_LOG.txt').write_text(q.stdout+q.stderr,encoding='utf-8');assert q.returncode==0,(q.stdout[-500:],q.stderr[-2000:]);(W/'DEPLOYED.json').write_text(q.stdout,encoding='utf-8');print(q.stdout,flush=True)
