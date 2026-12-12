"""Independent retained-byte, exact integer convolution and RO witness checks."""
from pathlib import Path
from fractions import Fraction as F
import json,pickle,hashlib,math
from a3_reader import verify_a3
from native_reader import selected_model_count,integer_polynomial_count,grid_row
from r05_fft_reader import _private_fft_cache
V='B1_v2_4_Eval_FFT_CDF_NoSubCap'
read=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load_case(path):
 g=pickle.loads((path/'node_to_factor.pkl').read_bytes());groups=[g[k] for k in sorted(g)] if isinstance(g,dict) else g
 costs=[float(x) for line in (path/'cost.txt').read_text().splitlines() for x in line.split('#')[0].split()]
 samples=[(path/('%d_sample.txt'%j)).read_text().split() for j in range(len(costs))]
 return {'path':path,'groups':groups,'costs':costs,'samples':samples,'ordered':{},'cache':{}}
def verify_record(root,o,d):
 for n,h in o['output_files'].items():assert sha(root/n)==h['sha256'] and (root/n).stat().st_size==h['bytes'],('file_SHA',n)
 assert 0<o['process_wall_seconds']<=600 and o['wall_clock_source']=='dedicated_wait_thread_from_before_Popen'
 raw=read(root/'S10_search.json');m=raw['BE_RO_model']
 assert raw['algorithm_version']==m['algorithm_version']==m['revision']==V
 assert raw['seed']==o['seed'] and raw['instance']==o['instance']
 assert raw['config']['no_cross_run_solutions'] and raw['config']['all_original_samples']
 assert raw['config']['LSS_reserve_seconds']==0 and raw['config']['search_launch_deadline_seconds']==598
 assert raw['config']['maximum_started_native_finish_seconds']==598 and raw['config']['native_single_call_seconds']==90
 stats=verify_a3(raw,d['groups'],d['costs'],d['samples'],o['capacity'])
 native=0
 for c in m['native_calls']:
  if 'certificate' not in c:continue
  z=c['certificate'];s=c['selection'];bins=z['bins'];cap=o['capacity']
  lo,den=selected_model_count(d,s,bins,cap,False)
  key=(tuple(s),bins,str(cap));cache=d.setdefault('upper_cache',{})
  if key not in cache:cache[key]=integer_polynomial_count([grid_row(d,j,bins,F(str(cap)),False,False) for j in s],bins)
  hi,den2=cache[key];assert (lo,hi,den)==(int(z['lower_numerator']),int(z['upper_numerator']),int(z['denominator'])) and den==den2
  assert z['strict_event']=='sum<T' and z['all_original_samples'] and z['method']=='exact_integer_upward_grid_count'
  assert z['accepted']==(lo*100>=99*den) and z['infeasible']==(hi*100<99*den)
  native+=1
 if o['rc'] or o.get('termination_reason'):
  assert raw['selected'] is None or o.get('termination_reason') is not None
  return {'valid':False,'failure_class':'resource_or_wall_guard' if o.get('termination_reason') else 'no_exact_CDF_output','model':stats,'native_certificates':native}
 result=read(root/'RESULT.json');complete=read(root/'COMPLETION.json');timing=read(root/'BE_RO_TIMING.json')['timing']
 assert result['status']==raw['status']=='completed' and result['algorithm_version']==V
 assert result['eval_mode']=='fft_plus_exact_cdf_only' and not result['lss_called'] and result['lss_evaluation_calls']==0
 assert result['acceptance_evaluator']=='exact_integer_CDF' and not result['final_lss_enforced'] and result['acceptance_threshold']==.99
 assert result['search_seed']==o['seed'] and result['rep']==o['rep'] and result['instance']==o['instance']
 assert result['search_deadline_sec']==598 and result['io_tail_reserve_sec']==2
 assert not (root/'ORIGINAL_LSS_DECISION_TRACE.json').exists()
 cert=result['certificate'];s=result['selection'];assert int(cert['lower_numerator'])*100>=99*int(cert['denominator'])
 eligible=sorted(m['certified_pool'],key=lambda p:(sum((F(d['costs'][j]) for j in p['selection']),F()),-next(a['private_probability'] for a in m['archive'] if a['selection']==p['selection']),p['selection']))
 assert eligible and s==eligible[0]['selection'] and cert==eligible[0]['certificate']
 actual=sum(d['costs'][j] for j in s);assert abs(result['cost']-actual)<1e-10
 assert result['found_seconds']==eligible[0]['found_seconds'] and 0<=result['found_seconds']<=o['process_wall_seconds']
 a=next(a for a in m['archive'] if a['selection']==s)
 assert result['p_fft']==a['private_probability'] and result['witness']==a['witness'] and result['witness_metric']==a['witness_metric'] and result['witness_omega']==a['omega']
 assert complete['all_output_files_fsynced'] and complete['start_includes_process_launch'] and complete['elapsed_before_completion_save']<=o['process_wall_seconds']
 assert timing['final_lss']==0 and all(float(x)>=-1e-4 for x in timing.values())
 wall=read(root/'B1_FULL_WALL_ACCOUNTING.json');assert wall['total_wall_sec']==o['process_wall_seconds'] and abs(sum(wall['components'].values())-o['process_wall_seconds'])<1e-5
 return {'valid':True,'cost':result['cost'],'found_seconds':result['found_seconds'],'CDF_lower':cert['lower'],'model':stats,'native_certificates':native}
