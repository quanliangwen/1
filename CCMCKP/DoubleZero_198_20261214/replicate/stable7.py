"""Aggregate exact same route families over epochs with no double-counting of slots."""
from scan7 import *
from functools import lru_cache
def longest(row,depth,k,H):
    ci,adj,times=graph(row)
    G=groups(pool(ci,adj,H))
    graph2=defaultdict(list)
    for a,options in G.items():
        for b,s,m in options:
            if len(s)==k:graph2[a].append((b,s,frozenset(m)))
    @lru_cache(None)
    def viable(a,blocked,visited,left):
        if not left:return True
        for b,s,m in graph2[a]:
            if ci[b] not in visited and not m&blocked and viable(b,frozenset(j for j in m if ci[j]==ci[b]),visited|{ci[b]},left-1):return True
        return False
    def walk(a,blocked,visited,path):
        left=depth-len(path)
        if not left:
            yield path
            return
        if viable(a,blocked,visited,left):
            for b,s,m in graph2[a]:
                if ci[b] not in visited and not m&blocked:
                    yield from walk(b,frozenset(j for j in m if ci[j]==ci[b]),visited|{ci[b]},path+(s,))
    for a in list(graph2):yield from walk(a,frozenset(),frozenset([ci[a]]),())
    viable.cache_clear()
def stable(ids,k,h='short',clean=False):
    depth=max(x[h][str(k)]['groups'] for n,x in ids.items() if str(k) in x[h])
    found={}
    for n,r in sorted(ids.items()):
        if r[h].get(str(k),{}).get('groups')!=depth:continue
        a=load(n);ci,adj,times=graph(a)
        for route in longest(a,depth,k,4 if h=='short' else len(ci)):
            edges=[e for seg in route for e in paths_in(seg)]
            left,end,loss=common(edges,times)
            if left>=end:continue
            stamp=tuple((a['links'][z.split(':')[0]][4],a['links'][z.split(':')[0]][5]) for z in edges)
            # exact device, directed link, operator, committed bandwidth and physical location keys
            nodes=tuple((ci[u],a['dev'][u][2]) for seg in route for p,e in seg for u in p)
            ident=(route,stamp,nodes)
            if ident not in found:found[ident]=[]
            found[ident].append((left,end,n,loss))
    def score(seq):
        right=0;count=complete=overlap=0;used=[]
        for lo,hi,n,m in sorted(seq):
            start=max(lo,right)
            if start<hi:
                count+=hi-start
                complete+=hi-start-(m>>(start-lo)).bit_count()
                used.append([n,start,hi])
            overlap+=min(start,hi)-lo
            right=max(right,hi)
        return count,complete,len(used),overlap,used
    win=max(found,key=lambda x:score(found[x])[:3] if not clean else (score(found[x])[1],score(found[x])[0]))
    N,V,q,dup,periods=score(found[win])
    rt=win[0];by=[[0]*k for _ in range(depth)]
    for j,lo,hi in periods:
        row=load(j);ci,adj,times=graph(row)
        check(rt,ci,row['links'])
        for i,s in enumerate(rt):
            for t,(p,e) in enumerate(s):
                l,h,lost=common(e,times)
                assert l<=lo<hi<=h
                by[i][t]+=hi-lo-((lost>>(lo-l))&((1<<(hi-lo))-1)).bit_count()
    return dict(distinct=len(found),depth=depth,items=k,count=N,complete=V,n_epochs=q,overlap=dup,used=periods,route=rt,valid=by)
if __name__=='__main__':
    ids={int(p.stem):json.loads(p.read_text()) for p in Path('result').glob('*.json')}
    for h in ['short','full']:
        for k in sorted(set(int(k) for z in ids.values() for k in z[h] if k.isdigit() and k!='0')):
            for clean in (False,True):
                s=stable(ids,k,h,clean)
                print(h,k,clean,{key:x for key,x in s.items() if key not in ['used','route','valid']},flush=True)
                Path(f'stable_{h}_{k}_{int(clean)}.json').write_text(json.dumps(s))
