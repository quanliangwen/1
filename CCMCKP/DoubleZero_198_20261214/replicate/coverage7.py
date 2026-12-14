"""Check whether any combination could pass 99% coverage even before imposing a latency threshold."""
from stable7 import *
from report7 import write,dest
def check_coverage(row,depth,H):
    ci,_,ts=graph(row)
    @lru_cache(None)
    def countmask(p,lo,hi):
        a,b,m=common(p,ts)
        assert a<=lo<hi<=b
        return (m>>(lo-a))&((1<<(hi-lo))-1)
    total=feas=complete=0;best=0
    for route in longest(row,depth,2,H):
        lo,hi,m=common([z for s in route for z in paths_in(s)],ts)
        if hi<=lo:continue
        total+=1;budget=(hi-lo)//100
        best=max(best,(hi-lo-m.bit_count())/(hi-lo))
        if m.bit_count()<=budget:complete+=1;feas+=1;continue
        cand=[{countmask(e,lo,hi) for p,e in s} for s in route]
        def viable(i,u):
            if i==len(cand):return True
            return any((u|x).bit_count()<=budget and viable(i+1,u|x) for x in cand[i])
        cand.sort(key=lambda s:-min(x.bit_count() for x in s))
        feas+=int(viable(0,0))
    return total,feas,complete,best
if __name__=='__main__':
    records={int(p.stem):json.loads(p.read_text()) for p in Path('result').glob('*.json')}
    rows=[]
    for mode,h in [('short',4),('full',10000)]:
        depth=max(z[mode]['2']['groups'] for z in records.values())
        for n,v in sorted(records.items()):
            if v[mode]['2']['groups']<depth:continue
            a=load(n);tot,feas,complete,best=check_coverage(a,depth,h)
            rows.append(dict(mode=mode,epoch=n,classes=depth,families=tot,at_least_one_selection_99=feas,joint_99=complete,max_joint_coverage=best))
            print(mode,n,tot,feas,complete,round(best,5))
    write('max_depth_coverage.csv',rows)
