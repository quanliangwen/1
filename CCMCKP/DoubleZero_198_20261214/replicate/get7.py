"""Fetch exactly the archived 198 public snapshots. Run from the replication directory with 22+ GB free."""
import urllib.request,xml.etree.ElementTree as ET,hashlib,time,shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
base='https://doublezero-contributor-rewards-mn-beta-snapshots.s3.us-east-1.amazonaws.com/'
def get(x):
    name=x.findtext('{*}Key')
    n=int(name.split('-')[2]);size=int(x.findtext('{*}Size'))
    assert name==f'mn-epoch-{n}-snapshot.json' and 31<=n<=228
    p=Path('snap',f'{n}.json')
    tmp=p.with_suffix('.tmp')
    if not p.exists():
        for i in range(6):
            try:
                offset=tmp.stat().st_size if tmp.exists() else 0
                if offset<size:
                    req=urllib.request.Request(base+name,headers={'Range':f'bytes={offset}-'} if offset else {})
                    with urllib.request.urlopen(req,timeout=120) as f:
                        assert f.headers['ETag'].strip('"')==x.findtext('{*}ETag').strip('"')
                        if f.status==206:assert f.headers['Content-Range']==f'bytes {offset}-{size-1}/{size}'
                        else:assert f.status==200;offset=0
                        with tmp.open('ab' if offset else 'wb') as out:shutil.copyfileobj(f,out)
                assert tmp.stat().st_size==size
                tmp.rename(p)
                break
            except Exception:
                if i==5:raise
                time.sleep(2**i)
    assert p.stat().st_size==size
    print(n,hashlib.sha256(p.read_bytes()).hexdigest(),flush=True)
if __name__=='__main__':
    Path('snap').mkdir(exist_ok=True)
    keys=ET.parse('s3index').findall('{*}Contents')
    assert len(keys)==198
    with ThreadPoolExecutor(4) as pool:list(pool.map(get,keys))
