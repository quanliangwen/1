"""Training-only benchmark/SLA construction. Does not access holdout paths."""
import hashlib,json,pickle,math
import numpy as np
from product_common import ROOT,SEED,option_name,write_json,sha
from exact_integer import cdf,threshold,proof,convolve

def main():
    frozen=json.loads((ROOT/'metadata/SELECTION_FROZEN.json').read_text(encoding='utf-8'))
    markets=frozen['markets'];samples={};seeds={}
    for market in markets:
        for o in market['options']:
            name=option_name(o['key']);pool=np.load(ROOT/'processed/train_pools'/(name+'.npz'))
            assert set(pool['flight_date']//10000)<={2022,2023}
            token=np.frombuffer(hashlib.sha256(name.encode()).digest()[:8],dtype='<u4')
            seed=[SEED,o['origin_market'],o['dest_market'],int(token[0]),int(token[1]),1]
            rng=np.random.default_rng(np.random.SeedSequence(seed));indices=rng.choice(len(pool['arr_delay_min']),500,replace=False)
            samples[name]=pool['arr_delay_min'][indices];seeds[name]=seed
    assert len({tuple(v) for v in seeds.values()})==len(seeds)
    prepared={}
    for m in [10,20,30,50]:
        options=[o for a in markets[:m] for o in a['options']]
        groups={};cursor=0
        for i,market in enumerate(markets[:m]):
            groups[i]=list(range(cursor,cursor+len(market['options'])));cursor+=len(market['options'])
        a=[samples[option_name(o['key'])] for o in options]
        cheap=[min(g,key=lambda fid:(options[fid]['fare_usd'],fid)) for g in groups.values()]
        prepared[m]=dict(options=options,groups=groups,samples=a,cheap=cheap)
    allproof={};chosen_rule=None
    for rule in ['mean_plus_2.33_std','p99']:
        attempts={};passed=True
        for m,p in prepared.items():
            def safety(fid):
                a=p['samples'][fid]
                return float(np.mean(a)+2.33*np.std(a,ddof=1)) if rule=='mean_plus_2.33_std' else float(np.quantile(a,.99,method='higher'))
            safe=[min(g,key=lambda fid:(safety(fid),fid)) for g in p['groups'].values()]
            sc,sd,sk=cdf([p['samples'][fid] for fid in safe]);cc,cd,ck=cdf([p['samples'][fid] for fid in p['cheap']])
            lower=threshold(sc,sd,199,200);upper=threshold(cc,cd,19,20)
            tight=(3*lower+upper+3)//4;loose=(45*lower+55*upper+99)//100
            for which in ['safe','cheap']:
                if max(tight,loose)-1>=(len(sc) if which=='safe' else len(cc)):
                    ids=safe if which=='safe' else p['cheap']
                    coeff,den=convolve([p['samples'][fid] for fid in ids],max(tight,loose)-1)
                    cumulative=[];running=0
                    for value in coeff:running+=value;cumulative.append(running)
                    if which=='safe':sc,sd,sk=cumulative,den,len(coeff)-1
                    else:cc,cd,ck=cumulative,den,len(coeff)-1
            tproof={str(t):dict(safe=proof(sc,sd,t,199,200),cheap=proof(cc,cd,t,19,20)) for t in [tight,loose]}
            ok=lower<upper and tight<loose and all(x['safe']['at_least_target'] and not x['cheap']['at_least_target'] for x in tproof.values())
            attempts[str(m)]=dict(status='PASS' if ok else 'FAIL',safe=safe,cheap=p['cheap'],L_safe=lower,U_cheap=upper,
                                  T_tight=tight,T_loose=loose,proofs=tproof,truncation_safe=sk,truncation_cheap=ck)
            passed &=ok;print('SLA',rule,m,lower,upper,tight,loose,ok,flush=True)
        allproof[rule]=attempts
        if passed:chosen_rule=rule;break
    write_json(ROOT/'metadata/STEP3_SLA_EXACT.json',dict(status='PASS' if chosen_rule else 'FAIL',safe_rule=chosen_rule,attempts=allproof))
    assert chosen_rule is not None,'Both permitted global safe-anchor rules failed; do not weaken SLA gates'
    manifest={};cases=[]
    for m,p in prepared.items():
        name=f'BTS_{m}_VARN_500_';folder=ROOT/'processed/benchmarks'/name;folder.mkdir(parents=True,exist_ok=False)
        (folder/'node_to_factor.pkl').write_bytes(pickle.dumps(p['groups'],protocol=4))
        (folder/'cost.txt').write_text(''.join('%.18e\n'%o['fare_usd'] for o in p['options']),encoding='ascii',newline='\n')
        for fid,(o,a) in enumerate(zip(p['options'],p['samples'])):
            (folder/f'{fid}_sample.txt').write_text(''.join(f'{int(v)}\n' for v in a),encoding='ascii',newline='\n')
            dist=dict(dist_type='us_bts_airline_empirical',sample_mean=float(np.mean(a)),sample_standard_deviation=float(np.std(a,ddof=1)),
                      market_pair=f"{o['origin_market']}-{o['dest_market']}",origin=o['origin'],dest=o['dest'],carrier=o['carrier'],
                      db1b_fare_usd=o['fare_usd'],train_cancel_rate=o['train_cancel_rate'])
            (folder/f'{fid}_dist.txt').write_text(''.join(f'{k} {v}\n' for k,v in dist.items()),encoding='ascii',newline='\n')
            o=dict(o,factor_id=fid,seed=seeds[option_name(o['key'])]);p['options'][fid]=o
        sla=allproof[chosen_rule][str(m)]
        write_json(folder/'instance_meta.json',dict(m=m,mode='VARN',L=500,P0=.99,cost_unit='USD',weight_unit='minute',
                   source_format='Official BTS pipe-delimited products',std_ddof=1,safe_rule=chosen_rule,sla=sla,
                   groups=p['groups'],options=p['options'],sample_seed_key='SHA256 of full city/airport/carrier option key',
                   dependence_assumption='Independent empirical draws across selected market options'))
        files=['cost.txt','node_to_factor.pkl']+[f'{fid}_sample.txt' for fid in range(len(p['options']))]
        manifest[name]={f:sha(folder/f) for f in files}
        for label,t in [('tight',sla['T_tight']),('loose',sla['T_loose'])]:
            cases.append(dict(index=len(cases)+1,instance=name,tmax=t,label=label,m=m,p0=.99))
    write_json(ROOT/'processed/benchmarks/BENCHMARK_MANIFEST.json',manifest)
    write_json(ROOT/'processed/benchmarks/CASES_BTS.json',cases)
    print('BUILT',len(cases),'cases; no holdout observations accessed',flush=True)

if __name__=='__main__':main()
