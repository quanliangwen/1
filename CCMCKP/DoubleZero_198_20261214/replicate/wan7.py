from transport7 import *
from concurrent.futures import ProcessPoolExecutor
def runone(n):
    row=load(n)
    obj={}
    for tag,H in (('short',4),('full',len(row['dev']))):
        res=transport(row,H)
        summary={};last=-1
        for k,v in sorted(res.items(),reverse=True):
            if k<=10 or last!=v['groups']:summary[k]=v
            last=v['groups']
        obj[tag]=summary
    p=Path('wan',str(n)+'.z')
    tmp=p.with_suffix('.tmp')
    tmp.write_bytes(zlib.compress(json.dumps(obj,separators=(',',':')).encode()))
    tmp.replace(p)
    return n,[(z.get(2,{}).get('groups',0),max(z,default=0)) for z in obj.values()]
if __name__=='__main__':
    Path('wan').mkdir(exist_ok=True)
    with ProcessPoolExecutor(3) as pool:
        while True:
            todo=[n for n in range(31,229) if Path('data',f'{n}.z').exists() and not Path('wan',f'{n}.z').exists()]
            for x in pool.map(runone,todo):print(x,flush=True)
            if len(list(Path('wan').glob('*.z')))>=198 or '--watch' not in sys.argv:break
            time.sleep(7)
