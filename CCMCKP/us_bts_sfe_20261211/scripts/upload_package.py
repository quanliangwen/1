from pathlib import Path
import json,subprocess,hashlib,urllib.parse,time
from curl_cffi import requests
W=Path(__file__).resolve().parents[1];D=W/'repository_stage';TAG='ccmckp-us-bts-b1-sfe-20261211';BASE='https://api.github.com/repos/quanliangwen/1'
cred=subprocess.run(['git','-c','http.proxy=','credential','fill'],input='protocol=https\nhost=github.com\n\n',capture_output=True,text=True,check=True,timeout=20);c=dict(x.split('=',1) for x in cred.stdout.splitlines() if '=' in x)
h={'Authorization':'Bearer '+c['password'],'Accept':'application/vnd.github+json','User-Agent':'Codex-B1-SFE'};s=requests.Session(impersonate='chrome')
def api(path,data=None,method=None):
 r=s.request(method or ('POST' if data is not None else 'GET'),BASE+path,json=data,headers=h,timeout=90)
 if r.status_code>=400:raise RuntimeError('GitHub HTTP '+str(r.status_code)+' '+r.text[:180])
 return r.json() if r.content else {}
r=s.get(BASE+'/releases/tags/'+TAG,headers=h,timeout=90)
if r.status_code==404:release=api('/releases',dict(tag_name=TAG,target_commitish='main',name='CCMCKP BTS B1 SFE: 30-seed retrospective comparison',body='480 predeclared runs: original .990 B1 and fixed .995 SFE, 8 cases and 30 search seeds, 600 seconds maximum each. Strict 2022-only inner SLA construction failed; no p-star was selected. Full sources, inputs, exact audit and native logs included. 2024 evaluation is retrospective and uses independent empirical marginals.',draft=False,prerelease=False,make_latest='false'))
else:
 assert r.status_code==200;release=r.json()
info=json.loads((W/'metadata/PACKAGE_VERIFIED.json').read_text());path=W/info['name'];data=path.read_bytes();assert hashlib.sha256(data).hexdigest()==info['sha256']
assets=api('/releases/'+str(release['id'])+'/assets?per_page=100');asset=next((a for a in assets if a['name']==path.name),None)
if asset is None:
 r=s.post(release['upload_url'].split('{')[0]+'?name='+urllib.parse.quote(path.name),data=data,headers=dict(h,**{'Content-Type':'application/zip'}),timeout=300)
 assert r.status_code==201,(r.status_code,r.text[:100]);asset=r.json()
assert asset['size']==len(data) and asset.get('digest')=='sha256:'+info['sha256']
r=s.get(asset['browser_download_url'],timeout=300);assert r.status_code==200 and hashlib.sha256(r.content).hexdigest()==info['sha256']
out=dict(status='PASS_REMOTE_BINARY_RETRIEVAL_SHA256',**info,url=asset['browser_download_url'],release_url=release['html_url'],remote_digest=asset['digest'])
(W/'metadata/DELIVERY_ASSET_VERIFIED.json').write_text(json.dumps(out,indent=2),encoding='utf-8',newline='\n');(D/'metadata/DELIVERY_ASSET.json').write_text(json.dumps(out,indent=2),encoding='utf-8',newline='\n')
readme=D/'README.md';text=readme.read_text(encoding='utf-8');text+='\n\n## 完整处理包\n\n[下载全部输入、源码、480次原生记录及报告]('+out['url']+')。远端资产 digest 和重新下载的文件 SHA256 均已验证：`'+info['sha256']+'`。\n';readme.write_text(text,encoding='utf-8',newline='\n')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();files={p.relative_to(D).as_posix():sha(p) for p in D.rglob('*') if p.is_file() and p.name!='REPOSITORY_SHA256.json'}
(D/'REPOSITORY_SHA256.json').write_text(json.dumps(files,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n');print(json.dumps(out),flush=True)
