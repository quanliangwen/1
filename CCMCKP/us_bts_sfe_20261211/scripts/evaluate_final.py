"""Evaluate fixed campaign outputs only after all predeclared runs terminate."""
from pathlib import Path
from collections import defaultdict
import json,sys,math,hashlib,statistics,argparse
import numpy as np
W=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dataset-root',type=Path,default=Path('E:/codex/CCMCKP/us_bts_mirror_20261210_work'));args=parser.parse_args();O=args.dataset_root
from exact_integer import convolve
source=json.loads((W/'metadata/CAMPAIGN_RESULTS.json').read_text());assert source.get('final',{}).get('status')=='COMPLETED'
outcomes=source['outcomes'];assert len(outcomes)==source['protocol']['registered']==480
assert len({x['identity'] for x in outcomes})==480
expected={(m,c['index'],s) for m in source['protocol']['methods'] for c in source['protocol']['cases'] for s in source['protocol']['seeds']}
assert {(x['method'],x['case']['index'],x['seed']) for x in outcomes}==expected
cache={};instance_cache={};future_cache={};training_cache={}
def load_instance(case):
 name=case['instance']
 if name not in instance_cache:
  f=O/'processed/benchmarks'/name;meta=json.loads((f/'instance_meta.json').read_text());cost=np.loadtxt(f/'cost.txt')
  instance_cache[name]=(f,meta,cost)
 return instance_cache[name]
def audit(case,selection):
 key=(case['instance'],case['tmax'],tuple(selection))
 if key in cache:return cache[key]
 folder,meta,cost=load_instance(case);assert len(selection)==case['m']
 assert all(fid in meta['groups'][str(i)] for i,fid in enumerate(selection))
 train=[];future=[];sizes=[];sparse=[]
 for fid in selection:
  tk=(case['instance'],fid)
  if tk not in training_cache:training_cache[tk]=np.loadtxt(folder/f'{fid}_sample.txt',dtype=np.int32)
  train.append(training_cache[tk]);o=meta['options'][fid];name='_'.join(map(str,o['key']))
  if name not in future_cache:
   pool=np.load(O/'processed/holdout_pools'/(name+'.npz'));assert set(pool['flight_date']//10000)<={2024};future_cache[name]=pool['arr_delay_min']
  a=future_cache[name];future.append(a);sizes.append(len(a))
  if len(a)<200:sparse.append(dict(fid=fid,key=o['key'],holdout_n=len(a)))
 def prob(arrays):
  if any(len(a)==0 for a in arrays):return dict(defined=False,passes_99=False,probability=None)
  coeff,d=convolve(arrays,case['tmax']-1);n=sum(coeff)
  return dict(defined=True,numerator=str(n),denominator=str(d),probability=n/d,passes_99=n*100>=d*99)
 value=dict(selection=selection,cost_usd=float(sum(cost[fid] for fid in selection)),train=prob(train),oos_2024=prob(future),holdout_sizes=sizes,sparse_options=sparse)
 cache[key]=value;return value
rows=[];native_checks=0
for x in outcomes:
 row={k:x[k] for k in ['identity','method','case','seed','valid','whole_seconds','returncode']};row['failure']=x.get('failure') or x.get('error') or x.get('termination_reason')
 if x['valid']:
  r=x['result'];a=audit(x['case'],r['selection']);c=r['certificate'];p=source['protocol']['methods'][x['method']]
  assert x['whole_seconds']<=600 and x['completion'] and x['returncode']==0 and not r['lss_called']
  assert math.isclose(a['cost_usd'],r['cost'],rel_tol=1e-12,abs_tol=1e-8)
  n=int(a['train']['numerator']);d=int(a['train']['denominator']);cd=int(c['denominator'])
  assert int(c['lower_numerator'])*d<=n*cd<=int(c['upper_numerator'])*d
  assert n*p['output_den']>=d*p['output_num'];native_checks+=1
  row.update(a);row['native_certificate_contains_independent_exact']=True
 row['sfe']=x.get('sfe');rows.append(row)
baselines={}
for case in source['protocol']['cases']:
 _,meta,_=load_instance(case);baselines[str(case['index'])]=dict(case=case,safe=audit(case,meta['sla']['safe']),cheap=audit(case,meta['sla']['cheap']))
 for anchor in ['safe','cheap']:
  p=baselines[str(case['index'])][anchor]['train'];n=int(p['numerator']);d=int(p['denominator']);assert n*200>=d*199 if anchor=='safe' else n*20<d*19
grouped=defaultdict(list)
for row in rows:grouped[(row['method'],row['case']['index'])].append(row)
def stats(a):
 if not a:return None
 return dict(n=len(a),mean=statistics.mean(a),std=statistics.stdev(a) if len(a)>1 else 0.,minimum=min(a),maximum=max(a),median=statistics.median(a))
summary=[]
for (method,index),group in sorted(grouped.items()):
 assert len(group)==30;valid=[r for r in group if r['valid']];oos=[r for r in valid if r['oos_2024']['defined']];qualified=[r for r in oos if r['oos_2024']['passes_99']];safe=baselines[str(index)]['safe']
 summary.append(dict(method=method,case=group[0]['case'],runs=30,distinct_returned_selections=len({tuple(r['selection']) for r in valid}),internal_certified=len(valid),internal_FSR=len(valid)/30,
  oos_qualified=len(qualified),oos_FSR=len(qualified)/30,cost_all_internal_certified=stats([r['cost_usd'] for r in valid]),
  oos_probability_all_returned=stats([r['oos_2024']['probability'] for r in oos]),cost_oos_qualified=stats([r['cost_usd'] for r in qualified]),
  relative_saving_vs_safe_all_internal=stats([1-r['cost_usd']/safe['cost_usd'] for r in valid]),wall_seconds=stats([r['whole_seconds'] for r in group]),
  sparse_selected_runs=sum(bool(r['sparse_options']) for r in valid),sfe_archive_complete_runs=sum(bool((r.get('sfe')or{}).get('complete')) for r in group),
  safe_cost=safe['cost_usd'],safe_oos_probability=safe['oos_2024']['probability'],safe_oos_qualified=safe['oos_2024']['passes_99']))
lookup={(r['method'],r['case']['index'],r['seed']):r for r in rows};paired=[]
raw_lookup={(r['method'],r['case']['index'],r['seed']):r for r in outcomes}
for c in source['protocol']['cases']:
 for seed in source['protocol']['seeds']:
  a=lookup[('B1_original',c['index'],seed)];b=lookup[('B1_SFE_fixed_0995',c['index'],seed)]
  pair=dict(case=c,seed=seed,original_valid=a['valid'],sfe_valid=b['valid'])
  nominal=raw_lookup[('B1_SFE_fixed_0995',c['index'],seed)].get('nominal_search_selected')
  pair['nominal_search_selection_matches_original']=bool(a['valid'] and nominal and a['selection']==nominal['selection'] and math.isclose(a['cost_usd'],nominal['cost'],rel_tol=1e-12,abs_tol=1e-8))
  if a['valid'] and b['valid']:
   pair.update(cost_premium_sfe=b['cost_usd']/a['cost_usd']-1,oos_probability_difference=b['oos_2024']['probability']-a['oos_2024']['probability'],both_oos_qualified=a['oos_2024']['passes_99'] and b['oos_2024']['passes_99'])
  paired.append(pair)
overall={m:dict(runs=240,internal_certified=sum(r['method']==m and r['valid'] for r in rows),oos_qualified=sum(r['method']==m and r['valid'] and r['oos_2024']['passes_99'] for r in rows),all_seeds_qualified_cases=sum(s['method']==m and s['oos_qualified']==30 for s in summary),distinct_returned_selections=sum(s['distinct_returned_selections'] for s in summary if s['method']==m)) for m in source['protocol']['methods']}
output=dict(status='PASS_INDEPENDENT_EXACT_AUDIT',scientific_status='Completed fixed .995 SFE comparison; temporal calibration blocked by preregistered 2022-only SLA prerequisite failure.',
 calibration_status=json.loads((W/'metadata/CALIBRATION_STATUS.json').read_text()),protocol_sha256=hashlib.sha256((W/'metadata/PROTOCOL_FROZEN.json').read_bytes()).hexdigest(),
 runs=480,independently_audited_native_certificates=native_checks,unique_solution_threshold_audits=len(cache),nominal_search_matches_original=sum(p['nominal_search_selection_matches_original'] for p in paired),paired_search_comparisons=len(paired),overall=overall,summary=summary,rows=rows,baselines=baselines,paired=paired,
 interpretation=['2024 was already observed in the earlier baseline study; this entire follow-up is retrospective, not a fresh blind test.',
 'Probabilities refer to independent empirical marginal products, conditional on completed non-diverted eligible flights. No population confidence bound.',
 'Thirty seeds quantify solver randomness on fixed samples, not thirty independent validation years. Nested market instances share observations.',
 'No globally calibrated p-star exists in this experiment. Five-point global-threshold calibration was not executed because no admissible full inner benchmark was produced.',
 'SFE evaluates native-generated archive candidates after nominal search inside the same 600s budget. This is an adaptation of the output enhancement mechanism, not DDALS replication.',
 'Cost statistics over internally certified solutions and OOS-qualified subsets are separately labelled; all failures remain in FSR denominators.'])
(W/'metadata/FINAL_EXACT_EVALUATION.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')
print(json.dumps(dict(status=output['status'],overall=overall,unique_solution_threshold_audits=len(cache)),ensure_ascii=False),flush=True)
