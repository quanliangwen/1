"""Collect certificates of the maximizing families and the complete epoch manifest."""
from scan7 import *
import csv,datetime,math
from functools import lru_cache
dest=Path('out7')
def write(name, rows):
    with (dest/name).open('w',encoding='utf-8-sig',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def utc(s):
    return datetime.datetime.fromtimestamp(s,datetime.timezone.utc).isoformat()
def read(ns,kind):
    if kind=='result':return {n:json.loads(Path(kind,f'{n}.json').read_bytes()) for n in ns}
    return {n:json.loads(zlib.decompress(Path(kind,f'{n}.z').read_bytes())) for n in ns}
def city(a,x):return a['cities'][a['dev'][x][1]]
def stops(a,r):
    return [r[0][0][0][0]]+[s[0][0][-1] for s in r]
def summary(name,n,v,a):
    r=v['route']
    allkeys={z for s in r for z in paths_in(s)}
    phases=[a['rtt'][e][0]-((a['rtt'][e][0]+UNIT//2)//UNIT)*UNIT for e in allkeys]
    assert sum(len({z.split(':')[0] for z in paths_in(s)}) for s in r)==len({z.split(':')[0] for z in allkeys})
    return dict(scheme=name,epoch=n,classes=len(r),options='|'.join(str(x) for x in v['items']),items=sum(v['items']),combinations=math.prod(v['items']),windows=v['windows'],all_complete=v['complete'],min_item=min(map(min,v['ok'])),max_item=max(map(max,v['ok'])),max_hops=max(len(e) for s in r for p,e in s),links=len({z.split(':')[0] for z in allkeys}),max_offset_s=(max(phases)-min(phases))/1e6,metros='>'.join(city(a,x) for x in stops(a,r)),devices='>'.join(a['dev'][x][0] for x in stops(a,r)))
def report(ns):
    dest.mkdir(exist_ok=True)
    data={n:load(n) for n in ns}
    R=read(ns,'result');W=read(ns,'wide');D=read(ns,'wan')
    rows=[];top=[];choices={};paths=[];quotes=[];per=[];keep={}
    for n,a in data.items():
        att=json.loads(Path('verify',f'{n}.json').read_bytes())
        ci,adj,times=graph(a)
        direct=pool(ci,adj,1)
        counts=Counter()
        for z in times:counts[z.split(':')[0]]+=1
        b=R[n]['short']['2v']
        r=dict(epoch=n,bytes=a['bytes'],sha256=a['sha256'],etag=att['etag'],integrity=att['test'],
           from_utc=utc(a['start']/1e6),to_utc=utc(a['end']/1e6),active_links=len(a['links']),links_observed=len(counts),series=len(times),
           samples=sum(a['rtt'][x][1] for x in times),zeros=sum(a['rtt'][x][2] for x in times),excluded=sum(a['excluded'].values()),ignored=sum(a['ignored'].values()),
           direct_intermetro_max=max(map(len,direct.values()),default=0),strict_4_groups=b['groups'],strict_4_slots=b['windows'],strict_4_complete=b['complete'],
           strict_any_groups=R[n]['full']['2v']['groups'],distinct_cross_4=D[n]['short']['2']['groups'],distinct_cross_any=D[n]['full']['2']['groups'],shared_4_groups=W[n]['short']['2']['groups'],shared_any_groups=W[n]['full']['2']['groups'],
           url=f'https://doublezero-contributor-rewards-mn-beta-snapshots.s3.us-east-1.amazonaws.com/mn-epoch-{n}-snapshot.json')
        rows.append(r)
        for kind,records in [('strict',R),('distinct',D),('shared',W)]:
            for h in ('short','full'):
                z=records[n][h]
                for k,v in z.items():
                    if kind=='strict' and not k.endswith('v'):continue
                    per.append(summary(kind+'_'+h+'_'+k.rstrip('v'),n,v,a))
    write('epochs.csv',rows);write('all_cases.csv',per)
    for kind,records in [('strict',R),('distinct',D),('shared',W)]:
        for h in ('short','full'):
            ks=sorted({int(k) for r in records.values() for k in r[h] if k.isdigit()})
            for k in ks:
                key=str(k)+('v' if kind=='strict' else '')
                poolr=[(n,r[h][key]) for n,r in records.items() if key in r[h]]
                if not poolr:continue
                n,v=max(poolr,key=lambda nv:(nv[1]['groups'],sum(nv[1]['items']),nv[1]['complete'],nv[1]['windows'],nv[0]))
                if k>10 and k!=max(ks):continue
                name=f'{kind}_{h}_{k}'
                top.append(summary(name,n,v,data[n]));choices[name]=(n,v)
    write('frontier.csv',top)
    for name,(n,v) in choices.items():
        a=data[n]
        for i,seg in enumerate(v['route'],1):
            for j,(p,e) in enumerate(seg,1):
                links=[x.split(':')[0] for x in e]
                L=[a['links'][x] for x in links]
                paths.append(dict(scheme=name,epoch=n,stage=i,option=j,start=city(a,p[0]),end=city(a,p[-1]),route='>'.join(a['dev'][x][0] for x in p),
                  device_keys='>'.join(p),links='>'.join(links),link_codes='>'.join(x[2] for x in L),contributors='>'.join(a['operators'].get(x[4],x[4]) for x in L),bottleneck_bps=min(x[5] for x in L),windows=v['windows'],positive_rtt=v['ok'][i-1][j-1],missing=v['windows']-v['ok'][i-1][j-1],cost=''))
                for u,w,x,lk in zip(p,p[1:],links,L):
                    if (n,x) in keep:continue
                    keep[n,x]=1
                    quotes.append(dict(epoch=n,link_pk=x,code=lk[2],link_type=lk[3],from_device=a['dev'][u][0],to_device=a['dev'][w][0],
                      from_metro=city(a,u),to_metro=city(a,w),contributor=a['operators'].get(lk[4],''),contributor_pk=lk[4],bandwidth_bps=lk[5],health=lk[6],committed_rate_bps='',term_months='',currency='',monthly_fee='',setup_fee='',quote_date='',source=''))
    write('paths.csv',paths);write('quotes.csv',quotes)
    (dest/'selected.json').write_text(json.dumps(choices,separators=(',',':'))+'\n')
    audit=dict(epochs=len(rows),bytes=sum(x['bytes'] for x in rows),integrity=dict(Counter(x['integrity'] for x in rows)),first=rows[0]['from_utc'],last=rows[-1]['to_utc'],
      positive=sum(x['samples']-x['zeros'] for x in rows),zero=sum(x['zeros'] for x in rows),series=sum(x['series'] for x in rows),excluded=sum(x['excluded'] for x in rows),
      links=len({e.split(':')[0] for a in data.values() for e,o in a['rtt'].items() if o[1]>o[2]}),link_fields=sorted(set(x for a in data.values() for x in a['fields'])),
      direct=dict(Counter(x['direct_intermetro_max'] for x in rows)),strict=dict(Counter(x['strict_4_groups'] for x in rows)),
      smallest_common=min(x['windows'] for x in per),most_complete_strict=max((z['short']['2s']['complete'],n) for n,z in R.items()))
    (dest/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(audit)
    for r in top:
        if r['scheme'].endswith(('_0','_2','_3','_4','_5')): print(*list(r.values())[:13])
if __name__=='__main__':report(range(31,229))
