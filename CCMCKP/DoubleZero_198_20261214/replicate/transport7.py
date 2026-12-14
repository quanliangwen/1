"""Sensitivity: a distinct inter-metro link per option, common local access allowed."""
from scan7 import *
from functools import lru_cache
def transport(row,H=4):
    c,adj,times=graph(row)
    ps=pool(c,adj,H)
    U={x:1<<i for i,x in enumerate(sorted(c))}
    M={x:1<<i for i,x in enumerate(sorted(set(c.values())))}
    options=defaultdict(list)
    for (a,b),choices in ps.items():
        if len(choices)<2:continue
        opts=[]
        for p,e in choices:
            x=sum(U[w] for w in p[1:-1] if c[w]==c[a])
            y=sum(U[w] for w in p[1:-1] if c[w]==c[b])
            opts.append((x,y,(p,e)))
        options[a].append((b,M[c[b]],opts))
    @lru_cache(None)
    def permitted(a,block):
        ans=[]
        for b,m,opts in options.get(a,()):
            left=[(y,pair) for x,y,pair in opts if not x&block]
            if len(left)<2:continue
            union={0}
            for y in set(y for y,p in left):
                union.update(y|u for u in list(union))
            for mask in sorted(union):
                z=tuple(pair for y,pair in left if y&mask==y)
                # Keep only one path per distinct inter-metro link, prefer fewer hops.
                best={}
                for p,e in sorted(z,key=lambda r:(len(r[1]),r)):
                    key,=[j for j,u,v in zip(e,p,p[1:]) if c[u]!=c[v]]
                    best.setdefault(key,(p,e))
                z=tuple(best.values())
                if len(z)>=2:ans.append((b,m,mask,z))
        return ans
    @lru_cache(None)
    def visit(a,visited,block):
        best={}
        for b,m,y,s in permitted(a,block):
            if visited&m:continue
            nexts=visit(b,visited|m,y)
            for k in range(2,len(s)+1):
                tail=nexts.get(k,(0,0,()))
                val=(1+tail[0],len(s)+tail[1])
                if val>best.get(k,(0,0))[:2]:best[k]=(*val,(s,)+tail[2])
        return best
    records={}
    for x in sorted(options):
        for k,(n,total,rt) in visit(x,M[c[x]],0).items():
            if (n,total)>records.get(k,(0,0))[:2]:records[k]=(n,total,rt)
    permitted.cache_clear();visit.cache_clear()
    ans={}
    for k,(n,total,rt) in records.items():
        # No two stages share any link or internal device; options in a stage are exclusive.
        used=set();links=set();end=None
        for seg in rt:
            a,b=seg[0][0][0],seg[0][0][-1]
            assert end is None or a==end
            assert all(p[0]==a and p[-1]==b and len(p)==len(set(p)) for p,e in seg)
            mids={j for p,e in seg for j in p[1:]}
            keys={key.split(':')[0] for p,e in seg for key in e}
            assert not links&keys and not used&mids
            used.update(mids|{a});links.update(keys)
            end=b
        ans[k]=dict(**stats(rt,times),route=rt)
    return ans
