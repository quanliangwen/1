from pathlib import Path
from datetime import datetime,timezone
from fractions import Fraction
import json,hashlib,sys,os
W=Path(os.environ.get('CCMCKP_WORK',str(Path(__file__).resolve().parent)));C=W/'campaign';D=Path(os.environ.get('CCMCKP_DATASET',r'E:/codex/CCMCKP/alibaba_plan2_3d_20261211_work/dataset'))
sys.path.insert(0,str(W/'deploy/readers'))
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'implementation/readers'))
from record_reader import record_root
from classify_failure import classify
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
OUT=Path(os.environ.get('CCMCKP_RESULT_DIR',str(W/'stage')));OUT.mkdir(exist_ok=True);FROZEN=OUT/'FROZEN_SOLUTIONS_BEFORE_OOS.json';assert not FROZEN.exists()
f=json.loads((C/'FINAL_AUDIT_STATISTICS.json').read_text());assert f['terminal']==180 and not f['failure']
P=json.loads((C/'PROTOCOL.json').read_text());pins=json.loads((D/'SHA256SUMS.json').read_text(encoding='utf-8'));rows=[]
all_source_pins=dict(P['source_pins']);all_source_pins.update(json.loads((C/'RECOVERY_ADDENDUM.json').read_text())['new_source_pins'])
for n,h in all_source_pins.items():assert sha(W/'implementation'/n)==h,n
for n,h in P['input_pins'].items():
 rel=n.split('/inputs/',1)[1]
 p=D/'processed/benchmarks'/rel if '/' in rel else W/'implementation/input_snapshots'/rel
 assert sha(p)==h,n
for ci in range(1,7):
 for rep in range(1,31):
  identity=f'i{ci:02d}_r{rep:02d}';p=C/'outcomes'/f'{identity}.json';o=json.loads(p.read_text());c=o['case'];a=o['audit']
  assert c['index']==ci and o['rep']==rep and o['seed']==20261210+rep
  classified=classify(o,C)
  r=dict(identity=identity,case=c,rep=rep,seed=o['seed'],valid=a['valid'],**classified,audit_errors=a['errors'],outcome_sha256=sha(p),archive_sha256=o['storage']['sha256'],whole_seconds=o['whole_seconds'],first_returned_cost_seconds=a.get('first_returned_cost_seconds'))
  if a['valid']:
   root=record_root(C,o);res=json.loads((root/'RESULT.json').read_text());s=res['selection'];assert s==a['selection'] and len(s)==c['m'] and set(i%c['m'] for i in s)==set(range(c['m']))
   costs=[float(v) for v in (D/'processed/benchmarks'/c['instance']/'cost.txt').read_text().split()]
   exact=sum((Fraction(costs[i]) for i in s),Fraction());assert str(exact)==a['exact_cost']
   r.update(cost=res['cost'],cost_exact=str(exact),selection=s,certificate=res['certificate'],result_sha256=hashlib.sha256((root/'RESULT.json').read_bytes()).hexdigest())
  rows.append(r)
representatives=[]
for ci in range(1,7):
 candidates=[r for r in rows if r['case']['index']==ci and r['valid']]
 representatives.append(min(candidates,key=lambda r:(Fraction(r['cost_exact']),r['rep'],r['selection'])) if candidates else dict(case_index=ci,valid=False))
payload=dict(schema='CCMCKP_frozen_B1_solutions_before_future_v1',created_utc=datetime.now(timezone.utc).isoformat(),algorithm=P['version'],protocol_sha256=sha(C/'PROTOCOL.json'),binary_sha256=P['original_binary_sha256'],actual_source_and_binary_pins_verified=len(all_source_pins),all_training_input_pins_verified=len(P['input_pins']),future_pools_opened=False,policy=P['representative_policy'],registered=180,rows=rows,representative_ids=[r.get('identity') for r in representatives],dataset_checksum_registry_sha256=sha(D/'SHA256SUMS.json'))
FROZEN.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('FROZEN',len(rows),'runs',payload['representative_ids'],'sha256',sha(FROZEN))
