"""Task-scoped GitHub checkpoint, optimistic non-forced main update."""
from pathlib import Path
import subprocess,json,time,hashlib,sys,urllib.parse,base64
from concurrent.futures import ThreadPoolExecutor
from curl_cffi import requests
W=Path(__file__).resolve().parents[1];D=W/'repository_stage';P='CCMCKP/us_bts_sfe_20261211'
cred=subprocess.run(['git','-c','http.proxy=','credential','fill'],input='protocol=https\nhost=github.com\n\n',capture_output=True,text=True,check=True,timeout=20)
c=dict(x.split('=',1) for x in cred.stdout.splitlines() if '=' in x);headers={'Authorization':'Bearer '+c['password'],'Accept':'application/vnd.github+json','User-Agent':'Codex-B1-SFE'}
session=requests.Session(impersonate='chrome')
def api(path,data=None,method=None):
 r=session.request(method or ('POST' if data is not None else 'GET'),'https://api.github.com/repos/quanliangwen/1'+path,headers=headers,json=data,timeout=90)
 if r.status_code>=400:raise RuntimeError('GitHub HTTP '+str(r.status_code)+' '+r.text[:180])
 return r.json() if r.content else {}
paths=sorted(x for x in D.rglob('*') if x.is_file());assert paths
tree=[]
for p in paths:
 entry=dict(path=P+'/'+p.relative_to(D).as_posix(),mode='100644',type='blob');data=p.read_bytes()
 try:entry['content']=data.decode('utf-8')
 except UnicodeDecodeError:entry['sha']=api('/git/blobs',dict(content=base64.b64encode(data).decode(),encoding='base64'))['sha']
 tree.append(entry)
for retry in range(3):
 head=api('/git/ref/heads/main')['object']['sha'];base=api('/git/commits/'+head)['tree']['sha']
 new=api('/git/trees',dict(base_tree=base,tree=tree))['sha'];commit=api('/git/commits',dict(message=sys.argv[1] if len(sys.argv)>1 else 'CCMCKP B1 SFE experiment checkpoint',tree=new,parents=[head]))['sha']
 try:api('/git/refs/heads/main',dict(sha=commit,force=False),'PATCH');break
 except Exception:
  if retry==2:raise
  time.sleep(2)
def verify(p):
 name=p.relative_to(D).as_posix();url='https://raw.githubusercontent.com/quanliangwen/1/'+commit+'/'+urllib.parse.quote(P+'/'+name,safe='/')
 for retry in range(3):
  try:
   r=requests.get(url,impersonate='chrome',timeout=60);assert r.status_code==200;h=hashlib.sha256(p.read_bytes()).hexdigest();assert hashlib.sha256(r.content).hexdigest()==h;return name,h
  except Exception:
   if retry==2:raise
   time.sleep(2)
with ThreadPoolExecutor(max_workers=4) as pool:hashes=dict(pool.map(verify,paths))
out=dict(status='PASS_REMOTE_SHA256',commit=commit,url='https://github.com/quanliangwen/1/tree/'+commit+'/'+P,files=hashes)
(W/'metadata'/('GITHUB_CHECKPOINT_'+commit[:12]+'.json')).write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')
print(json.dumps(dict(status=out['status'],commit=commit,url=out['url'],verified_files=len(hashes))),flush=True)
