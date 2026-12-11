"""Validate every included observation and certificate against independent methods."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
from decimal import Decimal
import json, pickle, hashlib, math
import numpy as np

W=Path(__file__).resolve().parents[1];S=W/'stage'
load=lambda p:json.loads(p.read_text(encoding='utf-8'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
index=load(S/'processed/ITEM_INDEX.json');cases=load(S/'processed/benchmarks/CASES.json')
source_members_checked=0
for name,subdir in [('SEBS_SOURCE_MANIFEST.json','sebs'),('SEBS_FLOW_SOURCE_MANIFEST.json','sebs_flow')]:
    for entry in load(W/'metadata'/name)['members']:
        p=W/'raw'/subdir/entry['path']
        assert p.stat().st_size==entry['bytes'] and sha(p)==entry['sha256']
        source_members_checked+=1
for entry in load(W/'metadata/SEBS_TASK_SEMANTICS_SOURCE_MANIFEST.json'):
    assert sha(W/'raw/sebs'/entry['path'])==entry['sha256']
    source_members_checked+=1
source_cache={};all_observed_ids=set();checked=0
for item in index:
    seen=set();bill=[]
    for i,r in enumerate(item['observation_provenance']):
        path=W/'raw/sebs'/r['source']
        if r['source'] not in source_cache:
            d=load(path); rows={}
            for inv in d['_invocations'].values():
                for key,value in inv.items():rows[hashlib.sha256(key.encode()).hexdigest()]=value
            source_cache[r['source']]=rows
        original=source_cache[r['source']][r['request_id_sha256']]
        assert Decimal(str(original['times']['client']))==r['client_us']
        assert original['times']['client_begin']==r['begin']
        assert r['request_id_sha256'] not in seen;seen.add(r['request_id_sha256'])
        gid=(item['implementation_workload'],r['request_id_sha256'])
        assert gid not in all_observed_ids;all_observed_ids.add(gid)
        assert r['partition']==('train' if i<item['training_size'] else 'holdout')
        b=original.get('billing',{});mem=b.get('_memory');duration=b.get('_billed_time')
        if mem is not None and float(mem)>0:assert int(mem)==item['memory_mb']
        if r['billing_gbs'] is not None:
            exact=Fraction(Decimal(str(mem)))*Fraction(Decimal(str(duration)))/1_024_000
            assert exact==Fraction(r['billing_gbs'])
            if r['partition']=='train':bill.append(exact)
        checked+=1
    assert len(bill)==item['cost_observations']
    assert sum(bill,Fraction())/len(bill)==Fraction(item['cost_fraction'])
    h=[int(x) for x in (S/f'processed/holdout/{item["factor_id"]}_holdout.txt').read_text().split()]
    assert h==[r['client_us'] for r in item['observation_provenance'] if r['partition']=='holdout']

certificate_cache={}
def packed_count(factors,up,T,L):
    # Independent Kronecker substitution in radix 2**64. Each coefficient <= L**m,
    # so coefficients cannot carry into adjacent bins. Python integer products are exact.
    key=(tuple(factors),up)
    if key not in certificate_cache:
        degree=0;poly=1
        for fid in factors:
            vals=[r['client_us'] for r in index[fid]['observation_provenance'] if r['partition']=='train']
            bins=[(v+999)//1000 if up else v//1000 for v in vals]
            histogram=Counter(bins);buf=bytearray((max(bins)+1)*8)
            for k,v in histogram.items():buf[k*8:k*8+8]=v.to_bytes(8,'little')
            poly*=int.from_bytes(buf,'little');degree+=max(bins)
        coefficients=np.frombuffer(poly.to_bytes((degree+1)*8,'little'),dtype='<u8')
        assert sum(map(int,coefficients))==L**len(factors)
        certificate_cache[key]=coefficients
    coeff=certificate_cache[key]
    return sum(map(int,coeff[:max(0,T//1000)]))

for scale in load(S/'processed/SCALES.json'):
    folder=S/'processed/benchmarks'/scale['name'];meta=load(folder/'instance_meta.json')
    groups=pickle.loads((folder/'node_to_factor.pkl').read_bytes()) # Our own generated pickle only.
    ids=[fid for row in groups.values() for fid in row]
    assert sorted(ids)==list(range(scale['items'])) and len(ids)==len(set(ids))
    costs=list(map(float,(folder/'cost.txt').read_text().split()))
    assert len(costs)==scale['items'] and all(math.isfinite(c) and c>0 for c in costs)
    samples=list(folder.glob('*_sample.txt'));assert len(samples)==scale['items']
    for fid in ids:
        values=list(map(int,(folder/f'{fid}_sample.txt').read_text().split()))
        assert values==[r['client_us'] for r in index[fid]['observation_provenance'] if r['partition']=='train']
        assert len(values)==scale['samples_per_item']
        assert costs[fid]==float(Fraction(index[fid]['cost_fraction']))
    for case in meta['cases']:
        cert=case['exact_reference_certificate'];L=scale['samples_per_item'];T=case['capacity_us']
        for anchor,label in [('tail_reference','tail'),('cheap_reference','cheap')]:
            sel=meta['references'][anchor]
            for up,bound in [(True,'lower'),(False,'upper')]:
                n=packed_count(sel,up,T,L)
                assert n==int(cert[f'{label}_{bound}_count'])
            # For m=3, enumerate the original microsecond triple sums, independently
            # checking that the quantized certificate brackets the unmodified samples.
            if scale['classes']==3:
                arrays=[np.array([r['client_us'] for r in index[fid]['observation_provenance'] if r['partition']=='train'],dtype=np.int64) for fid in sel]
                pair=(arrays[0][:,None]+arrays[1][None,:]).reshape(-1)
                exact=sum(int(np.count_nonzero(pair+v<T)) for v in arrays[2])
                assert int(cert[f'{label}_lower_count'])<=exact<=int(cert[f'{label}_upper_count'])
        assert int(cert['tail_lower_count'])*100>=int(cert['denominator'])*99
        assert int(cert['cheap_upper_count'])*100<int(cert['denominator'])*99

manifest=[]
for p in sorted((S/'processed').rglob('*')):
    if p.is_file():manifest.append(dict(path=p.relative_to(S).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
out=dict(status='PASS',scales=3,cases=6,items=31,source_observations_checked=checked,
    source_members_sha256_reverified=source_members_checked,
    distinct_source_json_files=len(source_cache),unmodified_sample_values=True,
    train_holdout_disjoint=True,source_memory_verified=True,
    input_layout_verified=True,costs_recomputed_from_original_billing=True,
    independent_certificate_method='Exact Python integer Kronecker substitution with radix 2**64',
    original_microsecond_brute_force_checked_for_m3=True,
    optimizer_executed=False,population_p99_guarantee=False,
    processed_files=manifest)
(S/'VALIDATION.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in out.items() if k!='processed_files'}),flush=True)
