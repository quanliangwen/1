"""Enumerate all one-metro-transition simple paths between device endpoints.
No pair of options reuses a link or internal device. A city is visited once.
"""
from extract import *
from itertools import groupby,chain
def graph(row):
    dev=row['dev']
    cities={x:rec[1] for x,rec in dev.items()}
    adj=defaultdict(list)
    obs=row['rtt']
    times={}
    for k,(u,v,*_) in sorted(row['links'].items()):
        for a,b in ((u,v),(v,u)):
            z=k+':'+a
            if z not in obs:continue
            t,n,loss,mask,mx=obs[z]
            w=(t+UNIT//2)//UNIT
            if n>loss and a!=b:
                times[z]=(w,w+n,int(mask,16))
                adj[a].append((b,z))
    return cities,adj,times
def pool(cities,adj,H):
    d=defaultdict(list)
    def rec(path,edges,crossed):
        a,x=path[0],path[-1]
        if crossed:d[a,x].append((path,edges))
        if len(edges)>=H:return
        for y,k in adj[x]:
            move=cities[x]!=cities[y]
            if y in path or (crossed and move):continue
            rec(path+(y,),edges+(k,),crossed or move)
    for a in sorted(adj):rec((a,),(),False)
    return d
def groups(paths):
    # A direct edge has no internal device. Distinct parallel edges are distinct options.
    out=defaultdict(list)
    for (a,b),ps in paths.items():
        if len(ps)<2:continue
        mids=[set(p[0][1:-1]) for p in ps]
        def extend(chosen,used,remain):
            if len(chosen)>=2:out[a].append((b,chosen,used))
            for ix,j in enumerate(remain):
                s=used|mids[j]
                r=[k for k in remain[ix+1:] if not s&mids[k]]
                if chosen or r:extend(chosen+(ps[j],),s,r)
        extend((),set(),list(range(len(ps))))
    return out
def display(row,segment):
    return [[row['dev'][z][0] for z in p] for p,e in segment]
def check(route,cities,edges):
    prev=None;used=set();visited=set();seen=set()
    for seg in route:
        u,v=seg[0][0][0],seg[0][0][-1]
        if prev:assert prev==u
        else:visited.add(cities[u])
        assert cities[v] not in visited and v not in used
        visited.add(cities[v])
        for p,ek in seg:
            assert p[0]==u and p[-1]==v and len(set(p))==len(p)
            assert [k for k,g in groupby(cities[x] for x in p)]==[cities[u],cities[v]]
            assert not used.intersection(p[1:-1])
            used.update(p[1:-1])
            for z,x,y in zip(ek,p,p[1:]):
                k,origin=z.split(':')
                assert k not in seen and origin==x and {x,y}==set(edges[k][:2])
                seen.add(k)
        used.update((u,v));prev=v
