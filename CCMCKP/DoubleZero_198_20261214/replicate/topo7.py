"""Inventory recorded link health and explicit topology memberships. No inference of deployed routes."""
from report7 import *
def run():
    rows=[]
    for name,(n,v) in json.loads((dest/'selected.json').read_bytes()).items():
        a=load(n)
        attr=json.loads(Path('verify',f'{n}.json').read_bytes())['attrs']
        r=v['route']
        keys={key.split(':')[0] for s in r for p,e in s for key in e}
        health=Counter(a['links'][k][-1] for k in keys)
        topo=[set(json.dumps(t) for t in attr[k][2]) for k in keys]
        wan=[];providers=[]
        for s in r:
            ckeys=set()
            for p,e in s:
                w,=[key.split(':')[0] for u,w,key in zip(p,p[1:],e) if city(a,u)!=city(a,w)]
                ckeys.add(w)
            wan.append(str(len(ckeys)));providers.append(str(len({a['links'][k][4] for k in ckeys})))
        rows.append(dict(scheme=name,epoch=n,links=len(keys),declared_ready=health['ReadyForService'],pending=health['Pending'],other_or_absent=len(keys)-health['ReadyForService']-health['Pending'],explicit_topology_keys_common=len(set.intersection(*topo)),no_topology_key=sum(not t for t in topo),distinct_intermetro_links='|'.join(wan),distinct_intermetro_contributors='|'.join(providers)))
    write('topology_checks.csv',rows)
    for x in rows:
        if x['scheme'].endswith('_2'):print(*x.values())
if __name__=='__main__':run()
