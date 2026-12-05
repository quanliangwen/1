"""Training-only SLA calibration, using exact Python-integer outcome counts."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
from datetime import datetime, timezone
import argparse, hashlib, json, math, pickle, sys
import numpy as np

SCALES=[10,20,30,50]
EXPECTED={10:(185,287,211,242),20:(213,341,245,284),30:(225,368,261,304),50:(269,555,341,427)}
POLICY='Exact integer-CDF train-only calibration: ceil(L_safe(q995) + {0.25, 0.55} * (U_cheap(q95) - L_safe(q995))); strict event sum < T; zero holdout/solver leakage'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def counts(samples,K):
    dp=[1]+[0]*K;den=1
    for a in samples:
        bins=Counter(int(x) for x in a);nxt=[0]*(K+1)
        for v,c in bins.items():
            if v>K:continue
            for k in range(v,K+1):
                if dp[k-v]:nxt[k]+=dp[k-v]*c
        dp=nxt;den*=len(a)
    return dp,den
def quantile(dp,den,num,div):
    total=0
    for k,v in enumerate(dp):
        total+=v
        if total*div>=den*num:return k+1,total
    raise AssertionError('Quantile beyond exact truncated support')
def probability(dp,den,T):
    n=sum(dp[:T]);return {'numerator':str(n),'denominator':str(den),'value':float(Fraction(n,den))}
def ceil_ratio(n,d):return (n+d-1)//d
def freeze(root):
    # Enforce that calibration cannot read any future/raw/source-pool data.
    reads=[];base=root.resolve()
    def guard(event,args):
        if event!='open' or not isinstance(args[0],(str,bytes)):return
        p=Path(args[0]).resolve()
        try:rel=p.relative_to(base).as_posix()
        except ValueError:return
        mode=args[1];flags=args[2]
        writable=(isinstance(mode,str) and any(x in mode for x in 'wax+')) or (isinstance(flags,int) and bool(flags & 3))
        if writable:return
        if any(s in rel.lower() for s in ['holdout','future_pools','cleaned_training_pools']) or rel.startswith('raw/'):
            raise RuntimeError('Forbidden calibration input: '+rel)
        reads.append(rel)
    sys.addaudithook(guard)
    bm=read(root/'processed/benchmarks/BENCHMARK_MANIFEST.json');parent=read(root/'metadata/PARENT_V1_SHA256SUMS.json')
    reports=[];cases=[]
    for m in SCALES:
        name=f'ALI_{m}_10_500_';d=root/'processed/benchmarks'/name
        meta=read(d/'instance_meta.json');groups=pickle.loads((d/'node_to_factor.pkl').read_bytes())
        assert groups=={i:[j*m+i for j in range(10)] for i in range(m)}
        cost=np.loadtxt(d/'cost.txt');samples=[]
        for fid in range(m*10):
            a=np.loadtxt(d/f'{fid}_sample.txt');assert len(a)==500 and np.all(np.isfinite(a)) and np.all(a>0) and np.all(a==np.floor(a))
            samples.append(a.astype(np.int64))
        safe=[min(g,key=lambda f:(float(samples[f].mean()+2.33*samples[f].std(ddof=0)),f)) for g in groups.values()]
        cheap=[min(g,key=lambda f:(cost[f],f)) for g in groups.values()]
        ref=meta['reference_solutions_for_training_SLA_only_never_solver_inputs']
        assert safe==ref['safe']['selection'] and cheap==ref['cheap']['selection']
        ds,den=counts([samples[f] for f in safe],1000);dc,denc=counts([samples[f] for f in cheap],1000);assert den==denc==500**m
        L,_=quantile(ds,den,199,200);U,_=quantile(dc,den,19,20);assert L<U
        tight=ceil_ratio(3*L+U,4);loose=ceil_ratio(9*L+11*U,20)
        assert (L,U,tight,loose)==EXPECTED[m],(m,L,U,tight,loose)
        report={'instance':name,'L_safe':L,'U_cheap':U,'T_tight':tight,'T_loose':loose,
                'arithmetic':'exact nonnegative integer counts / 500**m; no floating-point probability comparisons',
                'strict_event':'sum<T','independent_empirical_marginals':True,
                'safe_selection':safe,'cheap_selection':cheap,'safe_cost':float(cost[safe].sum()),'cheap_cost':float(cost[cheap].sum()),
                'L_safe_probability':probability(ds,den,L),'L_safe_previous_integer_probability':probability(ds,den,L-1),
                'U_cheap_probability':probability(dc,den,U),'U_cheap_previous_integer_probability':probability(dc,den,U-1),'cases':[]}
        for intensity,T in [('tight',tight),('loose',loose)]:
            ps=probability(ds,den,T);pc=probability(dc,den,T)
            assert int(ps['numerator'])*200>=den*199
            assert int(pc['numerator'])*20<den*19
            c={'index':len(cases)+1,'instance':name,'m':m,'tmax':T,'intensity':intensity,
               'safe_validation_probability':ps['value'],'cheap_validation_probability':pc['value'],
               'safe_exact_probability':ps,'cheap_exact_probability':pc,
               'nontrivial_gate_pass':True,'feasibility_gate_pass':True,'strict_event':'sum<T',
               'validation_method':'exact integer count convolution; train only','validation_is_MC_estimate_not_exact_CDF':False}
            cases.append(c);report['cases'].append(c)
        meta.setdefault('legacy_v1_T_tight',meta['T_tight']);meta.setdefault('legacy_v1_T_loose',meta['T_loose']);meta.setdefault('legacy_v1_SLA_policy',meta['SLA_policy'])
        meta.update({'schema':'Alibaba_train_only_tier_benchmark_v2_SLA_frozen','T_tight':tight,'T_loose':loose,
                     'SLA_policy':POLICY,'SLA_exact_verification':report,'SLA_status':'PASS_EXACT_CDF_UNIFIED_INTEGER_V2'})
        write(d/'instance_meta.json',meta)
        for p in d.iterdir():
            if p.name=='instance_meta.json':continue
            rel=p.relative_to(root).as_posix();assert sha(p)==parent[rel]['sha256'],rel
        # Cover both executable inputs and descriptive per-option metadata.
        bm[name]={p.name:sha(p) for p in sorted(d.iterdir()) if p.is_file()}
        reports.append(report)
        print(name,'L/U',L,U,'T',tight,loose,'PASS',flush=True)
    write(root/'processed/benchmarks/BENCHMARK_MANIFEST.json',bm)
    write(root/'processed/benchmarks/CASES.json',cases)
    audit={'status':'PASS','SLA_v2_all8_pass':True,'SLA_policy':POLICY,'instances':reports,
           'training_samples_changed':False,'costs_or_mapping_changed':False,'holdout_values_read_for_calibration':False,
           'solver_executed':False,'calibration_read_files':sorted(set(reads)),
           'note':'Only feasibility/nontrivial-reference gates are certified; these gates do not prove multidimensional optimization hardness or population reliability.'}
    write(root/'metadata/STEP2_SLA_FROZEN_V2.json',audit)
    write(root/'metadata/STEP3_VALIDATION_V2.json',{'status':'PASS','SLA_v2_all8_pass':True,'cases':cases,'all_unchanged_benchmark_SHA256_match_v1':True,'solver_executed':False,
          'baseline_layout_exception':'See V1_BASELINE_CONTENT_AUDIT.json; v1 content passes but original verifier fails a preexisting physical hardlink assertion.'})
    info=read(root/'DATASET_METADATA.json');info.update({'schema':'Alibaba_CCMCKP_local_data_delivery_v2_SLA_frozen',
        'SLA_status':'PASS_EXACT_CDF_UNIFIED_INTEGER_V2','parent_v1_manifest_sha256':sha(root/'metadata/PARENT_V1_SHA256SUMS.json'),
        'future_text_hardlinks':1100,'future_text_physical_fallback_copies':0,'SLA_policy':POLICY,
        'baseline_v1_original_verifier_status':'FAIL_PREEXISTING_SAMEFILE_ASSERTION',
        'baseline_v1_content_integrity_status':'PASS','utc':datetime.now(timezone.utc).isoformat()})
    write(root/'DATASET_METADATA.json',info)
    print('ALL_EIGHT_SLA_CASES_PASS',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent.parent)
    freeze(p.parse_args().root)
