"""Download a fixed public archive for offline replication. No authentication required."""
from concurrent.futures import ThreadPoolExecutor
import threading, time, sys
from pathlib import Path
import requests

REPO='feilongfl/stock_tushare_daily'
REV='25f9f4c0ec9413488f772a21e1720ec73aadc21c'
local=threading.local()
def download(name):
    if not hasattr(local,'session'): local.session=requests.Session()
    path=Path('archive')/name
    if path.exists(): return True
    for i in range(5):
        try:
            r=local.session.get(f'https://huggingface.co/datasets/{REPO}/resolve/{REV}/{name}',timeout=35)
            if r.status_code==429:
                time.sleep(max(int(r.headers.get('Retry-After',60)),30))
                continue
            r.raise_for_status()
            if r.content[:4]!=b'PAR1' or r.content[-4:]!=b'PAR1': raise ValueError('invalid file')
            path.write_bytes(r.content)
            return True
        except Exception as e:
            print(name,type(e).__name__,str(e)[:95],flush=True)
            time.sleep(2**i)
    return False
def main(start):
    root=Path('archive')
    root.mkdir(exist_ok=True)
    r=requests.get(f'https://huggingface.co/api/datasets/{REPO}/revision/{REV}',timeout=45)
    r.raise_for_status()
    files=sorted([d['rfilename'] for d in r.json()['siblings'] if d['rfilename'].endswith('.parquet') and d['rfilename'][:8]>=start],reverse=True)
    print(len(files),files[0],files[-1],flush=True)
    (root/'dates.txt').write_text('\n'.join(f[:8] for f in files))
    with ThreadPoolExecutor(8) as pool:
        results=[]
        for j,ok in enumerate(pool.map(download,files),1):
            results.append(ok)
            if j%50==0: print(j,sum(results),flush=True)
    if not all(results):raise RuntimeError('Missing files. Retry to resume.')
    print('Done',sum(results))
if __name__=='__main__': main(sys.argv[1] if len(sys.argv)>1 else '20220101')
