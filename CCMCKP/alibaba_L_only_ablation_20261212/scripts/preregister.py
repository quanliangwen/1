from pathlib import Path
import subprocess,json,hashlib,base64,time
from curl_cffi import requests
W=Path(__file__).resolve().parent;PREFIX='CCMCKP/alibaba_L_only_ablation_20261212/preregistration';API='https://api.github.com/repos/quanliangwen/1'
assert json.loads((W/'INPUT_VALIDATION.json').read_text())['status'].startswith('PASS_');assert not (W/'PREREGISTERED.json').exists()
c=subprocess.run(['git','-c','http.proxy=','credential','fill'],input='protocol=https\nhost=github.com\n\n',capture_output=True,text=True,check=True);secret=dict(x.split('=',1) for x in c.stdout.splitlines() if '=' in x)['password'];h={'Authorization':'Bearer '+secret,'Accept':'application/vnd.github+json','User-Agent':'Codex-CCMCKP-L-Ablation'};s=requests.Session(impersonate='chrome')
def api(p,d=None,method=None):
 r=s.request(method or ('POST' if d is not None else 'GET'),API+p,headers=h,json=d,timeout=90);assert r.status_code<400,(r.status_code,r.text[:100]);return r.json()
files=['BASE_FROZEN.json','ANALYSIS_PLAN.json','INPUTS_FROZEN.json','INPUT_VALIDATION.json','PAIRED_ORDER.json','RESOURCES.json','build_inputs.py','validate_inputs.py','controller.py']
entries=[];expected={}
for n in files:
 b=(W/n).read_bytes();g=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest();expected[PREFIX+'/'+n]=g;entries.append(dict(path=PREFIX+'/'+n,mode='100644',type='blob',content=b.decode('utf-8')))
for attempt in range(3):
 head=api('/git/ref/heads/main')['object']['sha'];tree=api('/git/trees',dict(base_tree=api('/git/commits/'+head)['tree']['sha'],tree=entries))['sha'];commit=api('/git/commits',dict(message='CCMCKP: preregister fixed-problem L-only paired ablation; 30 training draws, 24 conditions, 720 repaired-B1 runs',tree=tree,parents=[head]))['sha']
 try:api('/git/refs/heads/main',dict(sha=commit,force=False),'PATCH');break
 except Exception:
  if attempt==2:raise
remote=api('/git/trees/'+tree+'?recursive=1');assert not remote.get('truncated');lookup={x['path']:x['sha'] for x in remote['tree'] if x['type']=='blob'}
for n,g in expected.items():assert lookup.get(n)==g
q=dict(status='PREREGISTERED_AND_REMOTE_VERIFIED_BEFORE_SOLVER',commit=commit,report_url=f'https://github.com/quanliangwen/1/tree/{commit}/{PREFIX}',files=expected,analysis_plan_sha256=hashlib.sha256((W/'ANALYSIS_PLAN.json').read_bytes()).hexdigest());(W/'PREREGISTERED.json').write_text(json.dumps(q,indent=2)+'\n');print(json.dumps(q),flush=True)
