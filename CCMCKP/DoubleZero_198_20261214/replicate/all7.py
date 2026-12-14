from scan7 import *
from concurrent.futures import ProcessPoolExecutor
def go(n):
    a=load(n)
    ans={h:solve(a,h) for h in [4,len(a['dev'])+1000]}
    out=Path('result',f'{n}.json')
    tmp=out.with_suffix('.tmp')
    tmp.write_text(json.dumps({'short':ans[4],'full':list(ans.values())[-1]},separators=(',',':')))
    tmp.replace(out)
    return n, [(x['2']['groups'],x['0']['items'],max(int(k) for k in x if k.isdigit())) for x in ans.values()]
if __name__=='__main__':
    Path('result').mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        while True:
            todo=[n for n in range(31,229) if Path('data',f'{n}.z').exists() and not Path('result',f'{n}.json').exists()]
            for x in pool.map(go,todo):print(x,flush=True)
            if len(list(Path('result').glob('*.json')))>=198 or '--watch' not in sys.argv:break
            time.sleep(5)
