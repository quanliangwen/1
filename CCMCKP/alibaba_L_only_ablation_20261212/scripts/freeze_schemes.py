from pathlib import Path
from datetime import datetime,timezone
from fractions import Fraction as F
import json,hashlib,sys,shutil
W=Path(__file__).resolve().parent;C=W/'campaign';S=W/'stage';S.mkdir(exist_ok=True);sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
sys.path.insert(0,str(W/'implementation/readers'));from record_reader import record_root
P=json.loads((C/'PROTOCOL.json').read_text());final=json.loads((C/'FINAL.json').read_text());sealed=json.loads((C/'SEARCH_SEALED.json').read_text());R=json.loads((W/'RUN_REGISTRY.json').read_text());M=json.loads((W/'TRAINING_FILE_SHA256.json').read_text());B=json.loads((W/'BASE_FROZEN.json').read_text())
assert final['registered']==final['terminal']==720 and final['source_and_input_freeze'] and final['affinity_violations']==0 and final['over_600_count']==0
assert sha(W/'TRAINING_FILE_SHA256.json')==P['inventory_sha256'];assert sha(W/'ANALYSIS_PLAN.json')==P['analysis_plan_sha256']
for n,h in P['source_pins'].items():assert sha(W/'implementation'/n)==h,n
assert not (S/'FROZEN_SOLUTIONS_BEFORE_OOS.json').exists();rows=[];costs={}
for job in R:
 identity=job['identity'];c=job['case'];op=C/'outcomes'/f'{identity}.json';o=json.loads(op.read_text());a=o['audit'];assert o['case']==c and o['rep']==job['rep'] and o['seed']==job['seed'] and o['cpu']==job['cpu'] and not o['affinity_violations']
 before={k:v for k,v in o.items() if k!='audit'};assert hashlib.sha256((json.dumps(before,separators=(',',':'))+'\n').encode()).hexdigest()==sealed['outcomes'][identity]
 assert sha(C/o['storage']['archive'])==o['storage']['sha256']==sealed['archives'][identity]
 assert o['native_clock']['within_limit'] and o['whole_seconds']<=600
 root=record_root(C,o);meta=json.loads((root/'S10_search.run.json').read_text());assert meta['seed']==job['seed'] and meta['budget']==600 and meta['search_flow']=='be_ro_pure'
 for name,h in meta['input_sha256'].items():assert M['inputs/'+c['instance']+'/'+name]==h
 r=dict(identity=identity,case=c,rep=o['rep'],seed=o['seed'],cpu=o['cpu'],valid=a['valid'],whole_seconds=o['whole_seconds'],usage=o['usage'],peak_RSS_MiB=o['peak_rss_bytes']/2**20,native_clock=o['native_clock'],outcome_sha256=sha(op),archive_sha256=o['storage']['sha256'],audit_errors=a['errors'],scientific_failure=a.get('scientific_failure'),termination_reason=o.get('termination_reason'),first_returned_cost_seconds=a.get('first_returned_cost_seconds'))
 if a['valid']:
  z=json.loads((root/'RESULT.json').read_text());assert z['algorithm_version']==P['version'] and z['search_seed']==o['seed'] and z['rep']==o['rep'] and z['instance']==c['instance'];assert not z['lss_called'] and z['acceptance_threshold']==.99 and z['selection']==a['selection']
  anchor=next(x for x in B['base_instances'] if x['m']==c['m']);key=anchor['base_instance']
  if key not in costs:costs[key]=[float(v) for v in (W/'base'/key/'cost.txt').read_text().split()]
  ec=sum((F(costs[key][f]) for f in z['selection']),F());assert str(ec)==a['exact_cost'];assert int(z['certificate']['lower_numerator'])*100>=int(z['certificate']['denominator'])*99
  assert z['certificate']['method']=='exact_integer_lattice_dp' and z['certificate']['lower_numerator']==z['certificate']['upper_numerator'] and int(z['certificate']['denominator'])==c['L']**c['m']
  r.update(selection=z['selection'],cost=z['cost'],cost_exact=str(ec),certificate=z['certificate'])
 else:
  assert a.get('scientific_failure') or o.get('termination_reason') or o['native_clock']['hard_killed'],(identity,a)
 rows.append(r)
f=dict(schema='L_ablation_all_schemes_sealed_before_future_v1',registered=720,created_utc=datetime.now(timezone.utc).isoformat(),future_values_read=False,protocol_sha256=sha(C/'PROTOCOL.json'),analysis_plan_sha256=sha(W/'ANALYSIS_PLAN.json'),preregistration_commit=P['preregistration_commit'],rows=rows)
(S/'FROZEN_SOLUTIONS_BEFORE_OOS.json').write_text(json.dumps(f,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print('FROZEN_720_SCHEMES_VALID',sum(r['valid'] for r in rows),flush=True)
