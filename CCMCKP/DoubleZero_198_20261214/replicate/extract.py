"""Extract public DoubleZero serviceability and device RTT telemetry only (Python 3.10+)."""
from pathlib import Path
from collections import Counter, defaultdict
import hashlib, json, time, re, zlib, sys
UNIT=10_000_000
def pack(file, out):
    raw=file.read_bytes()
    sig=hashlib.sha256(raw).hexdigest()
    a=json.loads(raw)
    n=a['dz_epoch']
    assert int(file.stem)==n
    f=a['fetch_data']
    s=f['dz_serviceability']
    loc=s['locations']
    E=s['exchanges']
    D=s['devices']
    L=s['links']
    C=s['contributors']
    T=f['dz_telemetry']['device_latency_samples']
    cols=sorted({k for v in L.values() for k in v})
    row={'epoch':n,'sha256':sig,'bytes':len(raw),'network':a['metadata'].get('network'),
         'fields':cols,'datafields':sorted(f),'start':f.get('start_us'),'end':f.get('end_us'),
         'statuses':dict(Counter(v['status'] for v in L.values())),
         'operators':{k:v['code'] for k,v in C.items()},
         'cities':{k:v['code'] for k,v in E.items()},
         'dev':{k:[v['code'],v['exchange_pk'],v['location_pk'],v['status']] for k,v in D.items()},
         'links':{},'rtt':{},'count':len(T)}
    links=row['links']
    errors=Counter()
    ignored=Counter()
    for k,v in L.items():
        if v['status']!='Activated':continue
        u,w=v['side_a_pk'],v['side_z_pk']
        if any(dev not in D or D[dev]['exchange_pk'] not in E or D[dev]['status']!='Activated' for dev in [u,w]):
            ignored['device']+=1
            continue
        links[k]=[u,w,v['code'],v['link_type'],v.get('contributor_pk',''),v['bandwidth'],v.get('link_health','')]
    obs=row['rtt']
    dup=set()
    for t in T:
        k=t['link_pk']
        if k not in links:
            ignored['inactive_or_unknown']+=1
            continue
        u,v=t['origin_device_pk'],t['target_device_pk']
        if set(links[k][:2])!={u,v} or u==v or t['epoch']!=n:
            errors['endpoint_or_epoch']+=1
            continue
        if (t['origin_device_location_pk'],t['target_device_location_pk'])!=(D[u]['location_pk'],D[v]['location_pk']):
            errors['location']+=1
            continue
        start=t['start_timestamp_us']
        r=t['samples']
        if not r or start<=0:
            ignored['empty']+=1
            continue
        if t['sample_count']!=len(r) or t['sampling_interval_us']!=UNIT or min(r)<0:
            errors['count_interval_or_negative']+=1
            continue
        key=k+':'+u
        if key in obs or key in dup:
            errors['duplicate']+=1
            obs.pop(key,None)
            dup.add(key)
            continue
        num=r.count(0)
        # bit i is a missing RTT, not a delay of zero.
        mask=0 if not num else int(''.join('0' if x else '1' for x in reversed(r)),2)
        assert mask.bit_count()==num
        obs[key]=[start,len(r),num,format(mask,'x'),max(r)]
    row['excluded']=dict(errors)
    row['ignored']=dict(ignored)
    tmp=out.with_suffix('.tmp')
    tmp.write_bytes(zlib.compress(json.dumps(row,separators=(',',':')).encode()))
    tmp.replace(out)
def load(n):
    return json.loads(zlib.decompress(Path('data',str(n)+'.z').read_bytes()))
if __name__=='__main__':
    Path('data').mkdir(exist_ok=True)
    import traceback
    fail=set()
    while True:
        for file in sorted(Path('snap').glob('*.json')):
            out=Path('data',file.stem+'.z')
            if out.exists() or file in fail:continue
            try:
                pack(file,out)
                a=load(int(file.stem))
                print(file.stem,len(a['links']),len(a['rtt']),a['excluded'],a['ignored'],flush=True)
            except Exception:
                traceback.print_exc()
                fail.add(file)
        if len(list(Path('data').glob('*.z')))+len(fail)>=198 or '--watch' not in sys.argv:break
        time.sleep(6)
