"""Count route selections with at least 99% slots free of missing measurements, before any delay cap."""
from report7 import *
from itertools import product
def losses(rt,periods):
    loss=[[0]*len(s) for s in rt];total=0
    for n,left,right in periods:
        a=load(n);ci,_,ts=graph(a)
        check(rt,ci,a['links'])
        for i,seg in enumerate(rt):
            for j,(p,e) in enumerate(seg):
                f,g,m=common(e,ts)
                assert f<=left<right<=g
                loss[i][j]|=((m>>(left-f))&((1<<(right-left))-1))<<total
        total+=right-left
    return total,loss
def calculate(name,rt,periods,comp,nok):
    n,loss=losses(rt,periods)
    mask=0
    for i,s in enumerate(loss):
        for j,m in enumerate(s):
            assert n-m.bit_count()==nok[i][j]
            mask|=m
    assert n-mask.bit_count()==comp
    ok=[]
    for selection in product(*(range(len(s)) for s in rt)):
        m=0
        for i,j in enumerate(selection):m|=loss[i][j]
        ok.append(n-m.bit_count())
    return dict(scheme=name,epochs='|'.join(str(a[0]) for a in periods),classes=len(rt),items='|'.join(str(len(s)) for s in rt),slots=n,all_complete=comp,min_item=min(map(min,nok)),max_item=max(map(max,nok)),selections=len(ok),at_least_99pct_observable=sum(x*100>=99*n for x in ok),best_available=max(ok),worst_available=min(ok))
if __name__=='__main__':
    rows=[]
    for name,(n,v) in json.loads((dest/'selected.json').read_text()).items():
        if name.startswith('strict'):
            rows.append(calculate(name,v['route'],[(n,v['left'],v['end'])],v['complete'],v['ok']))
    for f in sorted(Path('.').glob('stable_*_?_?.json')):
        d=json.loads(f.read_bytes())
        rows.append(calculate(f.stem,d['route'],d['used'],d['complete'],d['valid']))
        (dest/f.name).write_bytes(f.read_bytes())
    write('availability.csv',rows)
    for row in rows:
        if row['classes']>=6:print(row['scheme'],*[val for k,val in row.items() if k not in ('scheme','epochs')])
