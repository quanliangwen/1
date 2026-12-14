from loose7 import *
from concurrent.futures import ProcessPoolExecutor
def runone(n):
    row=load(n)
    obj={}
    for tag,H in (('short',4),('full',len(row['dev']))):
        res=relaxed(row,H)
        summary={};last=-1
        for k,v in sorted(res.items(),reverse=True):
            if k<=10 or last!=v['groups']:summary[k]=v
            last=v['groups']
        obj[tag]=summary
    p=Path('wide',str(n)+'.z')
    tmp=p.with_suffix('.tmp')
    tmp.write_bytes(zlib.compress(json.dumps(obj,separators=(',',':')).encode()))
    tmp.replace(p)
    return n,[(z[2]['groups'],max(z),min(v['windows'] for v in z.values())) for z in obj.values()]
if __name__=='__main__':
    Path('wide').mkdir(exist_ok=True)
    with ProcessPoolExecutor(3) as pool:
        while True:
            todo=[n for n in range(31,229) if Path('data',f'{n}.z').exists() and not Path('wide',f'{n}.z').exists()]
            for x in pool.map(runone,todo):print(x,flush=True)
            if len(list(Path('wide').glob('*.z')))>=198 or '--watch' not in sys.argv:break
            time.sleep(7)
