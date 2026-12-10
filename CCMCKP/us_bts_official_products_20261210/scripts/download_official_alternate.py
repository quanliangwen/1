from pathlib import Path
import json,re,time,hashlib,zipfile
from datetime import datetime,timezone
from curl_cffi import requests
W=Path(__file__).resolve().parents[1]
products=json.loads((W/'metadata/OFFICIAL_PRODUCT_URLS.json').read_text(encoding='utf-8'))
ontime=json.loads((W/'metadata/OFFICIAL_ONTIME_URLS.json').read_text(encoding='utf-8'))
tasks=[]
for u in products:
 m=re.search(r'DB1B\.PUBLIC\.(202[23])(03|06|09|12)\.',u)
 if m:tasks.append(dict(url=u,kind='product',year=int(m[1]),period=int(m[2])//3))
for u in ontime:
 m=re.search(r'ONTIME\.TD\.(202[234])(\d\d)\.',u)
 if m:tasks.append(dict(url=u,kind='ontime_product',year=int(m[1]),period=int(m[2])))
tasks=sorted({x['url']:x for x in tasks}.values(),key=lambda x:(x['kind'],x['year'],x['period']))
assert len(tasks)==44,(len(tasks),tasks)
def write(p,j):p.write_text(json.dumps(j,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
write(W/'metadata/OFFICIAL_ALTERNATE_TASKS.json',tasks)
progress=dict(status='RUNNING',expected=44,files={},format='Official pipe-delimited product archives; semantic mapping validation pending',started_utc=datetime.now(timezone.utc).isoformat())
session=requests.Session(impersonate='chrome')
for i,t in enumerate(tasks,1):
 dst=W/'raw'/t['kind']/t['url'].rsplit('/',1)[-1];dst.parent.mkdir(parents=True,exist_ok=True)
 for attempt in range(1,4):
  try:
   if not dst.exists():
    print('GET',i,'/44',attempt,dst.name,flush=True)
    r=session.get(t['url'],timeout=180,stream=True)
    if r.status_code!=200:raise ValueError('HTTP '+str(r.status_code))
    tmp=dst.with_suffix('.part')
    try:
     with tmp.open('wb') as f:
      first=True
      for chunk in r.iter_content(chunk_size=1<<20):
       if not chunk:continue
       if first and not chunk.startswith(b'PK\x03\x04'):raise ValueError('Not ZIP')
       first=False;f.write(chunk)
    finally:r.close()
    with zipfile.ZipFile(tmp) as z:assert z.testzip() is None
    assert not dst.exists();tmp.rename(dst)
   with zipfile.ZipFile(dst) as z:
    assert z.testzip() is None
    members=[dict(name=x.filename,bytes=x.file_size,crc=x.CRC) for x in z.infolist()]
   h=hashlib.sha256()
   with dst.open('rb') as f:
    for b in iter(lambda:f.read(8<<20),b''):h.update(b)
   info=dict(**t,path=dst.relative_to(W).as_posix(),bytes=dst.stat().st_size,sha256=h.hexdigest(),crc='PASS',members=members)
   progress['files'][dst.name]=info;write(W/'metadata/OFFICIAL_DOWNLOAD_PROGRESS.json',progress)
   print('VERIFIED',i,'/44',dst.name,info['bytes'],flush=True);break
  except Exception as e:
   print('FAILED',type(e).__name__,str(e),flush=True)
   tmp=dst.with_suffix('.part')
   if tmp.exists():tmp.unlink()
   if attempt==3:
    progress.update(status='BLOCKED',failure=t,error=str(e));write(W/'metadata/OFFICIAL_DOWNLOAD_PROGRESS.json',progress);raise
   time.sleep(attempt*5)
 time.sleep(3)
progress['status']='PASS_ARCHIVE_INTEGRITY_ONLY';write(W/'metadata/OFFICIAL_DOWNLOAD_PROGRESS.json',progress)
frozen=W/'metadata/RAW_PRODUCT_SHA256SUMS.json'
if frozen.exists():assert json.loads(frozen.read_text(encoding='utf-8'))['files']==progress['files']
else:
 with frozen.open('x',encoding='utf-8',newline='\n') as f:json.dump(progress,f,ensure_ascii=False,indent=2)
print('ALL 44 OFFICIAL PRODUCT ARCHIVES CRC AND SHA256 VERIFIED',flush=True)
