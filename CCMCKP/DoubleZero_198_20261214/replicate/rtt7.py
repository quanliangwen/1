"""Read original RTT sequences again. Emit the aligned per-item sums (optional) and a diagnostic table."""
from report7 import *
def verify_selected(n,scheme,a,raw,v):
    source=json.loads(raw)['fetch_data']['dz_telemetry']['device_latency_samples']
    route=v['route']
    records={t['link_pk']+':'+t['origin_device_pk']:t for t in source}
    grid={};seen=set();prev=None;occupied=set()
    for i,seg in enumerate(route):
        keys=set();interiors=set()
        start=seg[0][0][0];finish=seg[0][0][-1]
        assert prev is None or prev==start
        for j,(vertices,links) in enumerate(seg):
            assert vertices[0]==start and vertices[-1]==finish and len(vertices)==len(set(vertices))==len(links)+1
            assert not set(vertices[1:])&occupied
            keyset={z.split(':')[0] for z in links}
            assert len(keyset)==len(links) and not keyset&seen
            if scheme.startswith('strict'):
                assert not keyset&keys and not set(vertices[1:-1])&interiors
            keys.update(keyset);interiors.update(vertices[1:-1])
            cols=[]
            for u,w,z in zip(vertices,vertices[1:],links):
                t=records[z]
                assert t['origin_device_pk']==u and t['target_device_pk']==w and t['epoch']==n and t['sampling_interval_us']==10000000
                lo=v['left']-((t['start_timestamp_us']+5000000)//10000000)
                assert lo>=0 and lo+v['windows']<=len(t['samples'])
                cols.append(t['samples'][lo:lo+v['windows']])
            vals=[sum(xs) if all(xs) else None for xs in zip(*cols)]
            assert sum(z is not None for z in vals)==v['ok'][i][j]
            grid[f'c{i+1}_i{j+1}_us']=vals
        prev=finish;seen.update(keys);occupied.update(interiors|{start,finish})
    assert sum(all(row) for row in zip(*grid.values()))==v['complete']
    if '--export' in sys.argv:
        with Path(f'{scheme}_e{n}_us.csv').open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['epoch','utc_slot']+list(grid))
            for m,vals in enumerate(zip(*grid.values())):w.writerow([n,utc((v['left']+m)*10),*vals])
    result=[]
    for name,col in grid.items():
        ok=sorted(x for x in col if x is not None)
        count=len(ok);idx=(len(col)*99+99)//100-1
        result.append(dict(scheme=scheme,epoch=n,item=name,windows=len(col),valid=count,lost=len(col)-count,minimum_us=min(ok) if count else '',median_low_us=ok[(count-1)//2] if count else '',p99_with_loss_as_failure_us=ok[idx] if idx<count else 'inf',maximum_us=max(ok) if count else ''))
    return result
def main():
    records=json.loads((dest/'selected.json').read_text())
    results=[]
    for n in sorted({n for n,v in records.values()}):
        a=load(n)
        raw=Path('snap',str(n)+'.json').read_bytes()
        assert hashlib.sha256(raw).hexdigest()==a['sha256']
        for name,(epoch,v) in records.items():
            if epoch==n:results+=verify_selected(n,name,a,raw,v)
        print(n,len(results),flush=True)
    write('rtt_checks.csv',results)
if __name__=='__main__':main()
