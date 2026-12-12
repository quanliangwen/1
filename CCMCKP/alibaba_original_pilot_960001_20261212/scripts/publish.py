from pathlib import Path
from urllib.parse import quote
import base64,hashlib,json,subprocess,time
from curl_cffi import requests
W=Path(__file__).resolve().parent;S=W/'stage';PREFIX='CCMCKP/alibaba_original_pilot_960001_20261212';TAG='ccmckp-alibaba-original-pilot-960001-20261212';BASE='https://api.github.com/repos/quanliangwen/1'
pack=json.loads((W/'PACKAGE_VERIFIED.json').read_text(encoding='utf-8'));assert pack['status']=='PASS_PACKAGE_INTEGRITY'
assert json.loads((S/'VALIDATION.json').read_text(encoding='utf-8'))['status'].startswith('PASS_')
cred=subprocess.run(['git','-c','http.proxy=','credential','fill'],input='protocol=https\nhost=github.com\n\n',capture_output=True,text=True,check=True,timeout=20)
password=dict(line.split('=',1) for line in cred.stdout.splitlines() if '=' in line)['password']
headers={'Authorization':'Bearer '+password,'Accept':'application/vnd.github+json','User-Agent':'Codex-CCMCKP-B1-OOS'};session=requests.Session(impersonate='chrome')
def api(p,d=None,method=None):
 for attempt in range(3):
  try:
   r=session.request(method or ('POST' if d is not None else 'GET'),BASE+p,headers=headers,json=d,timeout=90)
   assert r.status_code<400,(r.status_code,r.text[:150])
   return r.json() if r.content else {}
  except Exception:
   if attempt==2:raise
   time.sleep(2)
files={p.relative_to(S).as_posix():p for p in sorted(S.rglob('*')) if p.is_file()};files['PACKAGE_VERIFIED.json']=W/'PACKAGE_VERIFIED.json'
entries=[];expected={};digests={}
for rel,p in files.items():
 b=p.read_bytes();gitsha=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest();expected[PREFIX+'/'+rel]=gitsha;digests[rel]=hashlib.sha256(b).hexdigest();e=dict(path=PREFIX+'/'+rel,mode='100644',type='blob')
 if len(b)>100000 or p.suffix=='.xlsx' or b.startswith(b'\xef\xbb\xbf'):
  q=api('/git/blobs',dict(encoding='base64',content=base64.b64encode(b).decode()));assert q['sha']==gitsha;e['sha']=gitsha
 else:e['content']=b.decode('utf-8')
 entries.append(e)
print('PREPARED_REPOSITORY_FILES',len(entries),flush=True)
state=W/'PUBLISH_COMMIT.json'
if state.exists():
 q=json.loads(state.read_text(encoding='utf-8'));assert q['expected']==expected;commit=q['commit'];tree=q['tree']
else:
 for attempt in range(3):
  head=api('/git/ref/heads/main')['object']['sha'];base=api('/git/commits/'+head)['tree']['sha'];tree=api('/git/trees',dict(base_tree=base,tree=entries))['sha'];commit=api('/git/commits',dict(message='CCMCKP: original B1 seed960001 six-case pilot with packaged exact OOS and distinct L500 historical context',tree=tree,parents=[head]))['sha']
  try:api('/git/refs/heads/main',dict(sha=commit,force=False),'PATCH');break
  except Exception:
   if attempt==2:raise
 state.write_text(json.dumps(dict(commit=commit,tree=tree,expected=expected)))
print('COMMITTED',commit,flush=True)
remote=api('/git/trees/'+tree+'?recursive=1');assert not remote.get('truncated');lookup={x['path']:x['sha'] for x in remote['tree'] if x['type']=='blob'}
for n,h in expected.items():assert lookup.get(n)==h,n
for n in ['README.md','PILOT_SIX_CASES.csv','REUSED_THIRTY_PER_CASE.csv']:
 u=f'https://raw.githubusercontent.com/quanliangwen/1/{commit}/{PREFIX}/{quote(n)}';r=requests.get(u,impersonate='chrome',timeout=90);assert r.status_code==200 and hashlib.sha256(r.content).hexdigest()==digests[n],n
body=f'''同一组六个冻结算例，原版B1_v2_4_Eval_FFT_CDF_NoSubCap种子960001摸底。只上传25MiB训练包，保持600秒完整墙钟、0.99、严格sum<T、lss_called=false、FFT+Exact CDF。方案封存后实际调用随包05_evaluate_oos_exact.py并用独立整数多项式复算。既有原版每例30次单独复用，不冒充本轮新增。旧L500八例与本六例不同，不作控制L的显著性比较。

[报告](https://github.com/quanliangwen/1/tree/{commit}/{PREFIX})

Commit: `{commit}`'''
r=session.get(BASE+'/releases/tags/'+TAG,headers=headers,timeout=60)
if r.status_code==404:release=api('/releases',dict(tag_name=TAG,target_commitish=commit,name='原版B1种子960001六例摸底与随包精确OOS复核',body=body,draft=False,prerelease=False,make_latest='false'))
else:
 assert r.status_code==200;release=r.json();assert release['target_commitish']==commit
assets=api('/releases/'+str(release['id'])+'/assets?per_page=100');receipts=[]
for a in pack['assets']:
 p=W/a['name'];assert p.stat().st_size==a['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==a['sha256'];assert a['bytes']<2_000_000_000
 asset=next((x for x in assets if x['name']==p.name),None)
 if asset is None:
  print('UPLOADING',p.name,a['bytes'],flush=True)
  r=session.post(release['upload_url'].split('{')[0]+'?name='+quote(p.name),headers=dict(headers,**{'Content-Type':'application/octet-stream'}),data=p.read_bytes(),timeout=1800)
  assert r.status_code==201,(r.status_code,r.text[:200]);asset=r.json()
 assert asset['size']==a['bytes'] and asset.get('digest')=='sha256:'+a['sha256']
 full=a['bytes']<10_000_000
 if full:
  r=requests.get(asset['browser_download_url'],impersonate='chrome',timeout=120);assert r.status_code==200 and hashlib.sha256(r.content).hexdigest()==a['sha256']
 else:
  with p.open('rb') as fp:
   for start in [0,a['bytes']//2,a['bytes']-1024]:
    fp.seek(start);expected_bytes=fp.read(1024);r=requests.get(asset['browser_download_url'],headers={'Range':f'bytes={start}-{start+len(expected_bytes)-1}'},impersonate='chrome',timeout=90);assert r.status_code==206 and r.content==expected_bytes
 receipts.append(dict(**a,download_url=asset['browser_download_url'],github_digest=asset['digest'],public_full_download_verified=full,public_range_probes_verified=not full));print('VERIFIED_ASSET',p.name,flush=True)
receipt=dict(status='PASS_REMOTE_FILES_AND_RELEASE_CHECKSUMS',commit=commit,report_url=f'https://github.com/quanliangwen/1/tree/{commit}/{PREFIX}',pilot_csv_url=f'https://github.com/quanliangwen/1/raw/{commit}/{PREFIX}/PILOT_SIX_CASES.csv',remote_blobs_verified=len(expected),assets=receipts,release_url=release['html_url'])
(W/'DELIVERY_REMOTE_VERIFIED.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(receipt,ensure_ascii=False),flush=True)
# Publish the post-upload receipt as a separately checksummed release asset.
b=(W/'DELIVERY_REMOTE_VERIFIED.json').read_bytes();r=session.post(release['upload_url'].split('{')[0]+'?name=DELIVERY_REMOTE_VERIFIED.json',headers=dict(headers,**{'Content-Type':'application/json'}),data=b,timeout=90);assert r.status_code==201 and r.json().get('digest')=='sha256:'+hashlib.sha256(b).hexdigest()
