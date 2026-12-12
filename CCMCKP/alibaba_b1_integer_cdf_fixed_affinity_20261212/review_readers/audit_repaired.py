"""Independent row/KKT/FFT/exact-CDF/budget reader, no optimizer invocation."""
from pathlib import Path
from fractions import Fraction as F
import json,sys,pickle,time,traceback
H=Path(__file__).resolve().parent;sys.path.insert(0,str(H/'readers'));sys.path.insert(0,str(H/'readers_repaired'))
from record_reader import record_root
from a3_reader import verify_a3
from fast_integer_reader import count_files
from exact_product import probability
from fractions import Fraction
B=Path('/home/junhao/quan/parallel_test_solver/CCMKCP');V='B1_v2_4_Eval_FFT_CDF_NoSubCap_IntLattice_FeasFirst'
def verify(o,C,clock):
 begin=time.monotonic();errors=[];result={'valid':False,'errors':errors,'cost':None,'first_returned_cost_seconds':None}
 try:
  assert not o.get('termination_reason') and clock['within_limit'] and not clock['hard_killed'] and clock['all_descendants_reaped']
  assert 0<o['whole_seconds']<=600 and 0<clock['algorithm_complete_seconds']<=600 and clock['child_rc']==o['rc']
  root=record_root(C,o);raw=json.loads((root/'S10_search.json').read_text());m=raw['BE_RO_model']
  assert raw['algorithm_version']==m['algorithm_version']==m['revision']==V
  assert raw['seed']==o['seed'] and raw['config']['no_cross_run_solutions'] and raw['config']['all_original_samples']
  assert raw['config']['LSS_reserve_seconds']==0 and raw['config']['search_launch_deadline_seconds']==598
  assert raw['subproblem_wall_cap_policy']==m['subproblem_wall_cap_policy']=='global_remaining_only'
  assert raw['eval_mode']=='fft_plus_exact_cdf_only' and not raw['lss_called'] and not m['lss_called']
  c=o['case'];path=H/'inputs'/c['instance'];g=pickle.loads((path/'node_to_factor.pkl').read_bytes());groups=[g[k] for k in sorted(g)] if isinstance(g,dict) else g
  costs=[float(v) for line in (path/'cost.txt').read_text().splitlines() for v in line.split('#')[0].split()];samples=[(path/('%d_sample.txt'%j)).read_text().split() for j in range(len(costs))]
  exact=lambda s:sum((F(costs[j]) for j in s),F());stats=verify_a3(raw,groups,costs,samples,c['tmax']);certificates=0
  for call in m['native_calls']:
   if 'certificate' not in call:continue
   z=call['certificate'];s=call['selection'];cap=F(str(c['tmax']))
   if z.get('method')=='exact_integer_lattice_dp':
    arrays=[[Fraction(v) for v in samples[j]] for j in s]
    assert all(v.denominator==1 and v>=0 for row in arrays for v in row)
    cutoff=-(-cap.numerator//cap.denominator)
    # The fixed campaign has strictly positive observed milliseconds.
    lo,den=probability([[v.numerator for v in row] for row in arrays],cutoff);hi,den2=lo,den
    assert z['bins']==0 and z['integer_cutoff_exclusive']==str(cutoff) and z['point_certificate'] and z['lattice_unit']=='1'
   else:
    lo,den=count_files(path,s,cap,z['bins'],True);hi,den2=count_files(path,s,cap,z['bins'],False)
   assert den==den2==int(z['denominator']) and lo==int(z['lower_numerator']) and hi==int(z['upper_numerator'])
   assert z['accepted']==(lo*100>=den*99) and z['infeasible']==(hi*100<den*99);certificates+=1
  feasible=[q for q in m['queries'] if q['array_feasible']]
  result.update(reader_stats=stats,cdf_certificates_recomputed=certificates,gurobi_stats={'queries':len(m['queries']),'feasible_rows':len(feasible),'optimal_queries':sum(q['optimal_status'] for q in feasible),'query_time_limits':sum(q['solver_status'] in [9,11] for q in feasible),'query_status_counts':{str(z):sum(q['solver_status']==z for q in feasible) for z in sorted({q['solver_status'] for q in feasible})}})
  if not (root/'RESULT.json').exists() or o['rc']!=0:
   assert raw['selected'] is None and not m['certified_pool'] and o['rc']==1
   result.update(scientific_failure='no_exact_CDF_accepted_solution',whole_seconds=o['whole_seconds']);return result
  res=json.loads((root/'RESULT.json').read_text());assert res['algorithm_version']==V and res['subproblem_wall_cap_policy']=='global_remaining_only'
  assert res['status']=='completed' and res['search_seed']==o['seed'] and res['rep']==o['rep'] and res['instance']==c['instance']
  assert res['eval_mode']=='fft_plus_exact_cdf_only' and not res['lss_called'] and res['lss_evaluation_calls']==0 and res['acceptance_threshold']==.99
  assert not res['final_lss_enforced'] and res['LSS_finalization_seconds']==0 and res['io_tail_reserve_sec']==2 and res['search_deadline_sec']==598
  assert not (root/'ORIGINAL_LSS_DECISION_TRACE.json').exists()
  assert res['selection']==raw['candidate_shortlist'][0]['selection'] and len(raw['candidate_shortlist'])==1 and res['certificate']==raw['candidate_shortlist'][0]['certificate']
  assert int(res['certificate']['lower_numerator'])*100>=int(res['certificate']['denominator'])*99
  assert res['witness']['robust_feasible'] and res['witness']==next(a['witness'] for a in m['archive'] if a['selection']==res['selection'])
  s=res['selection'];assert exact(s)==min(exact(p['selection']) for p in m['certified_pool']) and abs(float(exact(s))-res['cost']) <= 8*len(s)*2.220446049250313e-16*max(1.,abs(res['cost']))
  first=min(p['found_seconds'] for p in m['certified_pool'] if exact(p['selection'])==exact(s));assert 0<=first<=o['whole_seconds']
  complete=json.loads((root/'COMPLETION.json').read_text());assert complete['all_output_files_fsynced'] and complete['start_includes_process_launch']
  timing=json.loads((root/'BE_RO_TIMING.json').read_text())['timing'];assert timing['final_lss']==0
  result.update(valid=True,cost=res['cost'],exact_cost=str(exact(s)),selection=s,first_returned_cost_seconds=first,whole_seconds=o['whole_seconds'])
 except Exception as e:errors.append(repr(e));result['traceback']=traceback.format_exc()[-3500:]
 finally:result['audit_seconds']=time.monotonic()-begin
 return result
if __name__=='__main__':
 o=json.loads(Path(sys.argv[1]).read_text());print(json.dumps(verify(o,Path(sys.argv[2]),json.loads(Path(sys.argv[3]).read_text())),separators=(',',':')))
