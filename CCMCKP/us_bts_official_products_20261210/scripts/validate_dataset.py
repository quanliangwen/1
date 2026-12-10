"""Read-only acceptance checks; writes only its evidence JSON.

It never changes raw archives, selection, samples, prices or thresholds.
"""
import json,pickle,zipfile,math
from collections import Counter
import numpy as np
from product_common import ROOT,sha,option_name,histogram_stats,write_json
from exact_integer import convolve

def main():
    raw=json.loads((ROOT/'metadata/RAW_PRODUCT_SHA256SUMS.json').read_text())
    assert len(raw['files'])==44
    for info in raw['files'].values():
        path=ROOT/info['path'];assert sha(path)==info['sha256']
        with zipfile.ZipFile(path) as z:assert z.testzip() is None
    frozen=json.loads((ROOT/'metadata/SELECTION_FROZEN.json').read_text())
    pool_checks={}
    for market in frozen['markets']:
        for o in market['options']:
            name=option_name(o['key'])
            train=np.load(ROOT/'processed/train_pools'/(name+'.npz'))
            future=np.load(ROOT/'processed/holdout_pools'/(name+'.npz'))
            assert (train['flight_date']//10000<=2023).all() and (train['flight_date']//10000>=2022).all()
            assert (future['flight_date']//10000==2024).all()
            assert train['flight_date'].max()<future['flight_date'].min()
            s=histogram_stats(Counter(map(int,train['arr_delay_min'])))
            for k in ['train_valid','train_p99']:assert s[k]==o[k]
            for k in ['train_mean','train_std']:assert abs(s[k]-o[k])<1e-9
            assert int((train['flight_date']>=20231001).sum())==o['q4_2023_valid']>=60
            pool_checks[name]=dict(train=len(train['flight_date']),holdout=len(future['flight_date']))
    bench=ROOT/'processed/benchmarks';assert not any('holdout' in p.name.lower() for p in bench.rglob('*'))
    manifest=json.loads((bench/'BENCHMARK_MANIFEST.json').read_text())
    cases=json.loads((bench/'CASES_BTS.json').read_text());assert len(cases)==8
    seen={};proofs=[]
    for folder in sorted(bench.glob('BTS_*')):
        meta=json.loads((folder/'instance_meta.json').read_text())
        groups=pickle.loads((folder/'node_to_factor.pkl').read_bytes());n=len(meta['options'])
        assert sorted(v for a in groups.values() for v in a)==list(range(n))
        assert len(groups)==meta['m'] and all(len(g)>=4 for g in groups.values())
        costs=(folder/'cost.txt').read_bytes().splitlines();assert len(costs)==n
        arrays=[]
        for o in meta['options']:
            fid=o['factor_id'];sample=(folder/f'{fid}_sample.txt').read_bytes();a=np.loadtxt(folder/f'{fid}_sample.txt',ndmin=1)
            assert a.shape==(500,) and np.isfinite(a).all() and (a>=0).all() and np.equal(a,np.floor(a)).all()
            assert math.isfinite(float(costs[fid])) and float(costs[fid])>0 and float(costs[fid])==o['fare_usd']
            name=option_name(o['key'])
            pool=np.load(ROOT/'processed/train_pools'/(name+'.npz'))['arr_delay_min']
            indices=np.random.default_rng(np.random.SeedSequence(o['seed'])).choice(len(pool),500,replace=False)
            assert len(set(map(int,indices)))==500 and np.array_equal(a,pool[indices])
            signature=(sample,costs[fid])
            if name in seen:assert signature==seen[name]
            else:seen[name]=signature
            hold=np.loadtxt(ROOT/'processed/holdout'/folder.name/f'{fid}_holdout.txt',ndmin=1)
            assert len(hold)==pool_checks[name]['holdout'] and np.isfinite(hold).all() and (hold>=0).all() and np.equal(hold,np.floor(hold)).all()
            arrays.append(a.astype(np.int32))
        for filename,h in manifest[folder.name].items():assert sha(folder/filename)==h
        for case in [c for c in cases if c['instance']==folder.name]:
            t=case['tmax'];row=dict(case_index=case['index'],m=meta['m'],T=t)
            for anchor in ['safe','cheap']:
                coeff,den=convolve([arrays[i] for i in meta['sla'][anchor]],t-1);num=sum(coeff)
                expected=meta['sla']['proofs'][str(t)][anchor]
                assert str(num)==expected['numerator'] and str(den)==expected['denominator']
                assert num*200>=den*199 if anchor=='safe' else num*20<den*19
                row[anchor]=dict(numerator=str(num),denominator=str(den),probability=num/den)
            proofs.append(row)
    smoke=json.loads((ROOT/'metadata/CPP_SMOKE.json').read_text());assert smoke['status']=='PASS'
    for row in smoke['results']:
        assert row['returncode']==0
        g=row['grid'];m=row['m'];expected=next(p for p in proofs if p['m']==m)
        assert g['accepted'] and g['strict_event']=='sum<T'
        assert g['denominator']==expected['safe']['denominator']
        assert int(g['lower_numerator'])<=int(expected['safe']['numerator'])<=int(g['upper_numerator'])
    sparse=[name for name,v in pool_checks.items() if v['holdout']<200]
    result=dict(status='PASS',raw_archives=44,frozen_markets=50,frozen_options=len(pool_checks),cases=len(proofs),
                independent_integer_recomputations=16,cpp_instance_and_exact_oracle_smokes=2,
                training_nested_byte_consistency=True,temporal_separation=True,
                holdout_under_200=sparse,holdout_min=min(v['holdout'] for v in pool_checks.values()),
                qualification='Data acceptance; full algorithm comparison is a separate stage',proofs=proofs)
    write_json(ROOT/'metadata/DATA_VALIDATION.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ['proofs','holdout_under_200']}),flush=True)

if __name__=='__main__':main()
