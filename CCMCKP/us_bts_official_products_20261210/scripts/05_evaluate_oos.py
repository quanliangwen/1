"""Read-only final evaluation; never feeds holdout outcomes back into construction/search."""
from pathlib import Path
import json, math, argparse
import numpy as np
from product_common import ROOT,option_name,write_json
from exact_integer import convolve

def probability(arrays,t):
    coeff,d=convolve(arrays,t-1);n=sum(coeff)
    return dict(numerator=str(n),denominator=str(d),probability=n/d,passes_99=n*100>=d*99)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,default=ROOT/'metadata/B1_RESULTS.json')
    parser.add_argument('--output',type=Path,default=ROOT/'metadata/B1_OOS_EXACT_EVALUATION.json')
    args=parser.parse_args()
    source=json.loads(args.results.read_text(encoding='utf-8'))
    assert len(source['outcomes'])==8 and source.get('final')=='COMPLETED'
    results=[];baselines=[]
    for outcome in source['outcomes']:
        case=outcome['case'];folder=ROOT/'processed/benchmarks'/case['instance']
        meta=json.loads((folder/'instance_meta.json').read_text(encoding='utf-8'));options=meta['options'];t=case['tmax']
        def evaluate(selection):
            assert len(selection)==case['m']
            assert all(fid in meta['groups'][str(i)] for i,fid in enumerate(selection))
            train=[np.loadtxt(folder/f'{fid}_sample.txt',dtype=np.int32) for fid in selection]
            future=[np.load(ROOT/'processed/holdout_pools'/(option_name(options[fid]['key'])+'.npz'))['arr_delay_min'] for fid in selection]
            train_p=probability(train,t);future_p=probability(future,t)
            return dict(selection=selection,cost_usd=sum(options[fid]['fare_usd'] for fid in selection),train_exact=train_p,
                        oos_2024_exact=future_p,holdout_sizes=[len(x) for x in future],
                        sparse_holdout_options=[dict(fid=fid,key=options[fid]['key'],n=len(a)) for fid,a in zip(selection,future) if len(a)<200])
        row=dict(case=case,seed=outcome['seed'],valid=outcome['valid'],whole_seconds=outcome.get('whole_seconds'))
        if outcome['valid']:
            result=outcome['result'];audit=evaluate(result['selection']);cert=result['certificate']
            assert result['algorithm_version']=='B1_v2_4_Eval_FFT_CDF_NoSubCap'
            assert result['eval_mode']=='fft_plus_exact_cdf_only' and not result['lss_called']
            assert outcome['whole_seconds']<=600 and audit['train_exact']['passes_99']
            assert math.isclose(result['cost'],audit['cost_usd'],rel_tol=1e-12,abs_tol=1e-8)
            n=int(audit['train_exact']['numerator']);d=int(audit['train_exact']['denominator']);cd=int(cert['denominator'])
            assert int(cert['lower_numerator'])*d<=n*cd<=int(cert['upper_numerator'])*d
            row.update(audit);row['native_certificate_contains_independent_exact']=True
        else:row['failure']=outcome.get('result',{}).get('reason',outcome.get('termination_reason'))
        base=dict(case=case,safe=evaluate(meta['sla']['safe']),cheap=evaluate(meta['sla']['cheap']))
        if outcome['valid']:
            row['cost_saving_vs_safe_fraction']=1-row['cost_usd']/base['safe']['cost_usd']
            row['oos_qualified_saving']=row['oos_2024_exact']['passes_99'] and base['safe']['oos_2024_exact']['passes_99']
        results.append(row);baselines.append(base)
        print('EXACT AUDIT',case['index'],row['valid'],row.get('oos_2024_exact',{}).get('probability'),flush=True)
    valid=[r for r in results if r['valid']]
    output=dict(status='PASS_AUDIT',algorithm='B1_v2_4_Eval_FFT_CDF_NoSubCap',seed=960001,repetitions=1,cases=8,
                budget_seconds=600,training_valid_cases=len(valid),training_FSR=len(valid)/8,
                oos_qualified_cases=sum(r['oos_2024_exact']['passes_99'] for r in valid),
                oos_FSR=sum(r['oos_2024_exact']['passes_99'] for r in valid)/8,
                event='sum of independent empirical delays < T',oos_window='2024-01-01 through 2024-12-31',
                method='Exact full integer convolution of all available 2024 observations for each selected option; no Monte Carlo',
                interpretation='OOS-RCL is probability under the independent empirical-product holdout distribution, not a joint-trajectory observation or a population confidence bound.',
                limitations=['Single seed per case, no statistical comparison against other algorithms.','17 of 533 frozen options have fewer than 200 holdout flights; selected sparse options are reported and never replaced.','Cancelled and diverted flights are excluded from delay pools; reported reliability is conditional on completed eligible flights.'],
                results=results,baselines=baselines)
    write_json(args.output,output)
    print('AUDIT COMPLETE',output['training_valid_cases'],output['oos_qualified_cases'],flush=True)

if __name__=='__main__':main()
