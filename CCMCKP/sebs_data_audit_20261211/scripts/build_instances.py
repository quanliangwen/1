"""Construct three observed-data CCMCKP scales, without simulating observations.

These are independent empirical task combinations, not an observed production chain.
All design rules are fixed below, before any optimizer is called. No optimizer is used.
"""
from pathlib import Path
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
import json, math, statistics, hashlib, pickle, shutil
import numpy as np

W=Path(__file__).resolve().parents[1];S=W/'stage';ROOT=W/'raw/sebs/data/performance/aws_perf_cost'
TASKS=[('120','uploader',['120']),('210','thumbnailer',['210_python']),
       ('311','compression',['311']),('411','image_recognition',['411']),('503','graph_bfs',['503'])]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def valid_number(x):
    try:return x is not None and math.isfinite(float(x))
    except (TypeError,ValueError):return False

generated=S/'processed'
if generated.exists():
    assert generated.resolve().is_relative_to((W/'stage').resolve()) and generated.name=='processed'
    shutil.rmtree(generated) # Task-local files from this builder only; no source or user file.
items=[];global_ids=set();dedup=0;missing_billing=0
for tid,tname,workloads in TASKS:
    task_items=[]
    for workload in workloads:
        for p in sorted((ROOT/workload/'perf-cost').glob('warm_results_*-processed.json')):
            memory=int(p.name.split('_')[2].split('-')[0]);d=json.loads(p.read_text())
            runtime=d.get('config',{}).get('experiments',{}).get('runtime',{})
            language=runtime.get('language');version=runtime.get('version');rows=[]
            for function,inv in d['_invocations'].items():
                for rid,r in inv.items():
                    times=r.get('times',{});bill=r.get('billing',{});stats=r.get('stats',{})
                    value=times.get('client')
                    assert valid_number(value) and float(value)>=0 and not stats.get('failure',False)
                    exact=Decimal(str(value));assert exact==exact.to_integral_value(), 'Preserve unexpected fractional microseconds'
                    observed=bill.get('_memory')
                    if valid_number(observed) and float(observed)>0:
                        assert int(observed)==memory, 'Warm source has conflicting allocation; audit required'
                    ident=(workload,rid)
                    if ident in global_ids:dedup+=1;continue
                    global_ids.add(ident)
                    duration=bill.get('_billed_time')
                    if valid_number(observed) and float(observed)>0 and valid_number(duration) and float(duration)>0:
                        # _memory is MB and _billed_time is ms. Convert exactly to GB*s.
                        cost=Fraction(Decimal(str(observed)))*Fraction(Decimal(str(duration)))/1_024_000
                    else:cost=None;missing_billing+=1
                    rows.append(dict(source=p.relative_to(W/'raw/sebs').as_posix(),
                        request_id_sha256=hashlib.sha256(rid.encode()).hexdigest(),
                        begin=times.get('client_begin',''),end=times.get('client_end',''),
                        delay_us=int(exact),compute_gbs=cost,cold=stats.get('cold_start')))
            rows.sort(key=lambda r:(r['begin'],r['request_id_sha256']))
            task_items.append(dict(task_id=tid,task_name=tname,workload=workload,
                provider='aws',region=d.get('config',{}).get('deployment',{}).get('region'),
                language=language,runtime_version=version,memory_mb=memory,rows=rows))
    task_items.sort(key=lambda r:(r['language'],str(r['runtime_version']),r['memory_mb']))
    items.extend(task_items)
minimum=min(len(i['rows']) for i in items)
L=minimum*4//5
assert minimum>=2 and L>=2
for fid,item in enumerate(items):
    item['factor_id']=fid;item['train']=item['rows'][:L];item['holdout']=item['rows'][L:]
    known=[r['compute_gbs'] for r in item['train'] if r['compute_gbs'] is not None]
    assert known
    c=sum(known,Fraction(0))/len(known);item['cost']=c;item['cost_observations']=len(known)
    a=sorted(r['delay_us'] for r in item['train']);item['p99']=a[math.ceil(.99*len(a))-1]
    assert len({r['request_id_sha256'] for r in item['rows']})==len(item['rows'])
    assert not(set(r['request_id_sha256'] for r in item['train'])&set(r['request_id_sha256'] for r in item['holdout']))

def counts(selection,round_up):
    # Sparse shifts with int64 arithmetic are exact: 160**5 is below 2**63.
    assert L**len(selection)<2**63
    dist=np.array([1],dtype=np.int64)
    for item in selection:
        a=np.array([r['delay_us'] for r in item['train']],dtype=np.int64)
        b=(a+999)//1000 if round_up else a//1000
        vals,ns=np.unique(b,return_counts=True)
        nxt=np.zeros(len(dist)+int(vals[-1]),dtype=np.int64)
        for v,n in zip(vals,ns):nxt[int(v):int(v)+len(dist)]+=dist*int(n)
        dist=nxt
    assert int(dist.sum())==L**len(selection)
    return np.cumsum(dist,dtype=np.int64)
def conservative_q99(cdf,m):
    denom=L**m
    # Smallest millisecond threshold whose strict CDF lower bound is at least .99.
    hits=np.flatnonzero(cdf*100>=denom*99)
    return (int(hits[0])+1)*1000
def bound(cdf,T_us):
    assert T_us%1000==0
    k=T_us//1000-1
    return 0 if k<0 else int(cdf[min(k,len(cdf)-1)])

all_cases=[];scales=[]
for m in [3,4,5]:
    included=[x for x in items if x['task_id'] in [t[0] for t in TASKS[:m]]]
    groups=[[x for x in included if x['task_id']==t[0]] for t in TASKS[:m]]
    cheap=[min(g,key=lambda x:(x['cost'],x['factor_id'])) for g in groups]
    tail=[min(g,key=lambda x:(x['p99'],x['factor_id'])) for g in groups]
    cc_up=counts(cheap,True);cc_down=counts(cheap,False)
    ct_up=counts(tail,True);ct_down=counts(tail,False)
    A=conservative_q99(ct_up,m);B=conservative_q99(cc_up,m)
    assert A<B, 'No reference interval; do not change task membership to manufacture a tradeoff'
    # Round up to whole milliseconds. These are experimental capacities, not source SLAs.
    tight=((3*A+B+3999)//4000)*1000
    loose=((9*A+11*B+19999)//20000)*1000
    assert A<=tight<loose<B
    name=f'SEBS_WARM_M{m}_NVAR_L{L}_';out=S/'processed/benchmarks'/name;out.mkdir(parents=True,exist_ok=True)
    mapping={i:[x['factor_id'] for x in g] for i,g in enumerate(groups)}
    assert sorted(fid for g in mapping.values() for fid in g)==list(range(len(included)))
    (out/'node_to_factor.pkl').write_bytes(pickle.dumps(mapping,protocol=4))
    (out/'groups.txt').write_text('\n'.join(' '.join(map(str,g)) for g in mapping.values())+'\n',encoding='ascii')
    (out/'cost.txt').write_text('\n'.join(format(float(x['cost']),'.18e') for x in included)+'\n',encoding='ascii')
    for x in included:
        (out/f'{x["factor_id"]}_sample.txt').write_text(''.join(str(r['delay_us'])+'\n' for r in x['train']),encoding='ascii')
    refs=dict(tail_reference=[x['factor_id'] for x in tail],cheap_reference=[x['factor_id'] for x in cheap],
        tail_reference_conservative_q99_us=A,cheap_reference_conservative_q99_us=B)
    case_rows=[]
    for label,T in [('tight',tight),('loose',loose)]:
        den=L**m;tl=bound(ct_up,T);tu=bound(ct_down,T);cl=bound(cc_up,T);cu=bound(cc_down,T)
        assert tl*100>=den*99, 'Feasibility certificate failed'
        assert cu*100<den*99, 'Cheapest reference not excluded; report a nonbinding case instead of hiding it'
        row=dict(instance=name,scale=m,case=label,capacity_us=T,capacity_ms=T/1000,
            event='sum of selected client latencies < capacity_us',target_numerator=99,target_denominator=100,
            exact_reference_certificate=dict(denominator=str(den),
                tail_lower_count=str(tl),tail_upper_count=str(tu),cheap_lower_count=str(cl),cheap_upper_count=str(cu),
                tail_probability_lower=tl/den,tail_probability_upper=tu/den,
                cheap_probability_lower=cl/den,cheap_probability_upper=cu/den,
                rounding_quantum_us=1000,arithmetic='exact int64 sparse counting convolution',
                explanation='Ceiling each original microsecond latency gives a probability lower bound; floor gives an upper bound. Solver input values are unchanged.'),
            capacity_origin='training-only experimental design; not a provider or customer SLA')
        case_rows.append(row);all_cases.append(row)
    meta=dict(name=name,classes=m,items=len(included),items_per_class=[len(g) for g in groups],samples_per_item=L,
        class_names=[t[1] for t in TASKS[:m]],latency_unit='microsecond',cost_unit='expected billed GB*s per invocation',
        cost_definition='Training mean of billed memory MB times billed duration ms / 1024000; missing billing rows remain latency observations and are omitted only from the cost mean.',
        protocol='source warm experiment; observed cold flags are not used to trim observations',
        input_semantics='One real deployment option per functional task; sum of independent empirical client latencies.',
        observed_production_chain=False,native_end_to_end_sla=False,cross_task_joint_distribution_observed=False,
        input_selection='First 3, 4, or 5 functional benchmark IDs in numerical order; no selection by optimizer outcomes.',
        split='First L chronological observations within each measured item; remaining observations held out. Different item runs do not share one calendar cutoff.',
        threshold_rule='25% and 55% between conservative training q99 thresholds of the per-class lowest marginal q99 reference and the lowest mean billing reference, rounded upward to ms.',
        references=refs,cases=case_rows)
    write(out/'instance_meta.json',meta)
    scales.append(dict(name=name,classes=m,items=len(included),items_per_class=[len(g) for g in groups],samples_per_item=L,
        train_records=len(included)*L,holdout_records=sum(len(x['holdout']) for x in included),
        holdout_per_item= [min(len(x['holdout']) for x in included),max(len(x['holdout']) for x in included)],
        tight_us=tight,loose_us=loose,finite_choices=math.prod(len(g) for g in groups)))

index=[]
for x in items:
    fid=x['factor_id'];pool=S/'processed/pools';pool.mkdir(exist_ok=True)
    (pool/f'{fid}_all_client_us.txt').write_text(''.join(str(r['delay_us'])+'\n' for r in x['rows']),encoding='ascii')
    hold=S/'processed/holdout';hold.mkdir(exist_ok=True)
    (hold/f'{fid}_holdout.txt').write_text(''.join(str(r['delay_us'])+'\n' for r in x['holdout']),encoding='ascii')
    index.append(dict(factor_id=fid,task_id=x['task_id'],task=x['task_name'],implementation_workload=x['workload'],
        provider=x['provider'],region=x['region'],language=x['language'],runtime_version=x['runtime_version'],memory_mb=x['memory_mb'],
        source_files=sorted(set(r['source'] for r in x['rows'])),pool_size=len(x['rows']),training_size=L,holdout_size=len(x['holdout']),
        cost_gbs=float(x['cost']),cost_fraction=str(x['cost']),cost_observations=x['cost_observations'],
        observed_cold_flags=sum(r['cold'] is True for r in x['rows']),
        observation_provenance=[dict(partition='train' if i<L else 'holdout',client_us=r['delay_us'],
            request_id_sha256=r['request_id_sha256'],source=r['source'],begin=r['begin'],
            billing_gbs=str(r['compute_gbs']) if r['compute_gbs'] is not None else None) for i,r in enumerate(x['rows'])]))
write(S/'processed/ITEM_INDEX.json',index)
write(S/'processed/benchmarks/CASES.json',all_cases)
write(S/'processed/SCALES.json',scales)
policy=dict(source='SeBS official original performance records',source_mode='warm',provider='AWS only',
    actual_functional_tasks=5,selected_implementation_workloads=5,observed_deployment_options=len(items),
    thumbnail_implementation_policy='Python JPEG implementation only; Node.js PNG implementation differs in output format and resize semantics and is not pooled as an interchangeable choice.',
    min_original_samples=minimum,training_rule='floor(0.8 * minimum original valid item sample count)',L=L,
    pooled_duplicate_records_removed=dedup,missing_billing_observations=missing_billing,
    artificial_tiers=False,simulated_samples=False,oversampling=False,tail_trimming=False,
    sample_values_modified=False,optimizer_called=False,
    holdout_used_for_selection_or_capacity=False,
    role='Measured-marginal CCMCKP benchmark, not a real production end-to-end P99 SLA validation',scales=scales)
write(S/'CONSTRUCTION_POLICY.json',policy)
print(json.dumps(policy,ensure_ascii=False),flush=True)
