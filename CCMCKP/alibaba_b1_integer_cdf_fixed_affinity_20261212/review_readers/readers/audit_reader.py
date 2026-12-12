from pathlib import Path
from record_reader import record_root
from audit_one import load_case,verify_record,read,sha
from r05_fft_reader import _private_fft_cache
from datetime import datetime,timezone
import json,statistics,os,traceback
B=Path('/home/junhao/quan/parallel_test_solver/CCMKCP');H=Path(__file__).resolve().parent
assert Path.cwd()==B and B in H.parents
P=read(H/'PROTOCOL.json');REPS=int(os.environ.get('BE_AUDIT_REPS',P['repetitions']));pilot=REPS!=P['repetitions']
errors=[]
if sha(H/'PROTOCOL.json')!=read(H/'LAUNCH.json')['protocol_sha256']:errors.append('protocol_changed')
for n,h in P['source_and_binary_pins'].items():
 if sha(H/n)!=h:errors.append('source:'+n)
for n,h in P['input_pins'].items():
 if sha(B/n)!=h:errors.append('input:'+n)
outcomes=[read(p) for p in (H/'outcomes').glob('*.json') if read(p)['rep']<=REPS]
expected={(a['name'],c['index'],r) for a in P['arms'] for c in P['cases'] for r in range(1,REPS+1)}
if len(outcomes)!=len(expected) or {(o['arm'],o['case_index'],o['rep']) for o in outcomes}!=expected:errors.append('coverage_or_duplicates')
if not pilot:
 c=read(H/'COMPLETED.json')
 if c['terminal']!=P['total_runs'] or c['pending'] or c['phase']!='completed':errors.append('not_naturally_complete')
rows=[]
for case in P['cases']:
 d=load_case(B/'benchmark'/case['instance'])
 for o in sorted([o for o in outcomes if o['case_index']==case['index']],key=lambda z:z['rep']):
  row={k:o[k] for k in ['identity','case_index','instance','capacity','rep','seed','arm','rc','process_wall_seconds','termination_reason']};row.update(valid=False,errors=[])
  try:
   assert o['seed']==P['seed_base']+o['rep'] and o['instance']==case['instance'] and o['capacity']==case['tmax']
   if o['rc'] and not (record_root(H,o)/'S10_search.json').exists():
    assert o.get('termination_reason') is not None,'unexpected_failure_without_raw';row['failure_class']='resource_or_wall_guard'
   else:row.update(verify_record(record_root(H,o),o,d))
  except BaseException as e:row['errors'].append(type(e).__name__+':'+str(e));row['traceback']=traceback.format_exc(limit=4)
  rows.append(row)
  if len(rows)%10==0:print(json.dumps({'audited':len(rows),'valid':sum(r['valid'] for r in rows)},ensure_ascii=False),flush=True)
 _private_fft_cache.clear()
groups=[]
for c in P['cases']:
 rr=[r for r in rows if r['case_index']==c['index']];vv=[r for r in rr if r['valid']]
 vals=[r['cost'] for r in vv];best=min(vals) if vals else None;hits=[r for r in vv if r['cost']==best]
 groups.append({'case_index':c['index'],'instance':c['instance'],'capacity':c['tmax'],'terminal':len(rr),'valid':len(vv),'best':best,'avg':statistics.mean(vals) if len(vv)==REPS else None,'std':statistics.stdev(vals) if len(vv)==REPS and REPS>1 else 0. if len(vv)==REPS else None,'best_hits':len(hits),'best_first_mean_seconds':statistics.mean(r['found_seconds'] for r in hits) if hits else None,'whole_mean_seconds':statistics.mean(r['process_wall_seconds'] for r in rr) if rr else None,'whole_max_seconds':max((r['process_wall_seconds'] for r in rr),default=None)})
report={'schema':'B1_FFT_CDF_independent_audit_v1','utc':datetime.now(timezone.utc).isoformat(),'terminal':len(rows),'independent_valid':sum(r['valid'] for r in rows),'global_errors':errors,'rows':rows,'groups':groups,'sample_std_ddof':1,'LSS_calls':0,'scope':'Independent replay of retained rows/private FFT/RO208bit witnesses/native integer certificates/provenance/clock; empirical product probability, not true-distribution probability; no global optimizer claim'}
name='PILOT_INDEPENDENT_AUDIT.json' if pilot else 'FINAL_AUDIT_STATISTICS.json'
(H/name).write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({k:report[k] for k in ['terminal','independent_valid','global_errors']},ensure_ascii=False),flush=True)
raise SystemExit(1 if errors or any(r['errors'] for r in rows) else 0)
