from graph7 import *
def paths_in(s):return [key for p,e in s for key in e]
def common(keys,times):
    left=max(times[k][0] for k in keys)
    right=min(times[k][1] for k in keys)
    if right<=left:return left,left,0
    loss=0
    for k in keys:
        start,_,m=times[k]
        loss|=m>>(left-start)
    return left,right,loss&((1<<(right-left))-1)
def stats(route,times):
    keys=[k for s in route for k in paths_in(s)]
    a,b,mask=common(keys,times)
    n=b-a
    return dict(groups=len(route),items=[len(s) for s in route],windows=n,complete=n-mask.bit_count(),
        left=a,end=b,ok=[[n-((common(e,times)[2]>>(a-common(e,times)[0]))&((1<<n)-1)).bit_count() for p,e in s] for s in route])
def solve(row,h,allow_mix=True):
    cities,adj,times=graph(row)
    paths=pool(cities,adj,h)
    by=groups(paths)
    result={}
    masks={x:1<<i for i,x in enumerate(sorted(cities))}
    cm={x:1<<i for i,x in enumerate(sorted(set(cities.values())))}
    ks=list(range(2,1+max((len(opts) for l in by.values() for b,opts,used in l),default=1)))
    for k in ks+([0] if allow_mix else []):
        # Only the cities at the junction can have shared vertices. Pareto-filter by internal device set and window containment.
        g=defaultdict(list)
        for a,opts in by.items():
            seen=defaultdict(list)
            for b,s,used in opts:
                if k and len(s)!=k:continue
                u,v,m=common(paths_in(s),times)
                if u>=v:continue
                x=sum(masks[p] for p in used if cities[p]==cities[a])
                y=sum(masks[p] for p in used if cities[p]==cities[b])
                seen[b,len(s)].append((x,y,u,v,m,s))
            for (b,num),rows in seen.items():
                non=[]
                for x,y,u,v,m,s in sorted(rows,key=lambda r:((r[0]|r[1]).bit_count(),r[2]-r[3],r[4].bit_count())):
                    if any(x&X==X and y&Y==Y and U<=u and V>=v and (M>>(u-U))&((1<<(v-u))-1)&~m==0 for X,Y,U,V,M in non):continue
                    non.append((x,y,u,v,m))
                    g[a].append((b,cm[cities[b]],x,y,u,v,m,s))
        best=(0,0,0,0);winner=();best_valid=best;clean=();best_sample=(0,0,0);single=()
        def visit(a,visited,occupied,left,right,route):
            nonlocal best,winner,best_valid,clean,best_sample,single
            for b,c,x,y,u,v,m,s in g.get(a,()):
                if visited&c or occupied&x:continue
                lo,hi=max(left,u),min(right,v)
                if lo>=hi:continue
                rr=route+(s,)
                size=(len(rr),sum(map(len,rr)))
                if size>best[:2] or (size==best[:2] and hi-lo>=best_valid[2]) or hi-lo>=best_sample[0]:
                    ok=hi-lo-common([q for step in rr for q in paths_in(step)],times)[2].bit_count()
                    key=(*size,hi-lo,ok)
                    if key>best:best,winner=key,rr
                    valid=(*size,ok,hi-lo)
                    if valid>best_valid:best_valid,clean=valid,rr
                    if (ok,len(rr),hi-lo)>best_sample:best_sample,single=(ok,len(rr),hi-lo),rr
                visit(b,visited|c,y,lo,hi,rr)
        for a in g:visit(a,cm[cities[a]],0,0,10**15,())
        if winner:
            check(winner,cities,row['links'])
            for name,rt in [(str(k),winner),(str(k)+"v",clean),(str(k)+"s",single)]:
                check(rt,cities,row["links"])
                result[name]=dict(**stats(rt,times),route=rt)
    return result
if __name__=='__main__':
    for e in map(int,sys.argv[1:]):
        row=load(e)
        for h in [4,1000]:
            t=time.time()
            result=solve(row,h)
            print(e,h,round(time.time()-t,2),[(k,v['groups'],v['windows'],v['complete']) for k,v in result.items()])
