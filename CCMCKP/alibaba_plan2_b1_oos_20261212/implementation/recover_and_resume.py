from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,subprocess,os,time,shutil
H=Path(__file__).resolve().parent;C=H/'campaign';B=H.parent.parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,indent=2)+'\n')
assert not (C/'RECOVERY_ADDENDUM.json').exists()
while not (C/'FINAL_AUDIT_STATISTICS.json').exists():time.sleep(2)
f=json.loads((C/'FINAL_AUDIT_STATISTICS.json').read_text())
assert f['terminal']==6 and f['failure']=='first_wave_technical_or_storage_gate',f
old=C/'recovery_original_records';old.mkdir()
for n in ['FINAL_AUDIT_STATISTICS.json','FIRST_WAVE_GATE.json','STATE.json']:
 shutil.copyfile(C/n,old/n)
P=json.loads((C/'PROTOCOL.json').read_text())
for n,h in P['source_pins'].items():assert sha(H/n)==h,n
for n,h in P['input_pins'].items():assert sha(B/n)==h,n
corrections=[]
for p in sorted((C/'outcomes').glob('*.json')):
 o=json.loads(p.read_text())
 if not o['audit']['errors']:continue
 assert 'float(exact(s))' in o['audit'].get('traceback',''),o['audit']
 shutil.copyfile(p,old/p.name)
 q=subprocess.run(['python3',str(H/'audit_cost_roundoff_fix.py'),str(p),str(C),str(C/'clocks'/(o['identity']+'.json'))],capture_output=True,text=True,check=True)
 a=json.loads(q.stdout);assert a['valid'] and not a['errors'],a
 corrections.append(dict(identity=o['identity'],original_outcome_sha256=sha(old/p.name),unchanged_raw_archive_sha256=o['storage']['sha256']))
 o['audit']=a;o['audit_roundoff_fix']='RECOVERY_ADDENDUM.json';write(p,o)
write(C/'RECOVERY_ADDENDUM.json',dict(created_utc=datetime.now(timezone.utc).isoformat(),reason='Audit compared two equivalent positive-double sums with bitwise equality. Observed discrepancy 5.684341886080802e-14. Algorithm output and exact rational minimum policy unchanged.',cost_tolerance='8*m*IEEE_double_epsilon*max(1,abs(cost))',original_protocol_sha256=sha(C/'PROTOCOL.json'),optimizer_reruns=0,remaining_runs=174,corrections=corrections,new_source_pins={n:sha(H/n) for n in ['audit_cost_roundoff_fix.py','controller_resume.py','recover_and_resume.py']}))
write(C/'RECOVERY_READY.json',dict(ready=True,previous_six_runs_preserved=True))
# Remove only obsolete terminal marker, whose exact bytes are archived above.
(C/'FINAL_AUDIT_STATISTICS.json').unlink()
with (C/'controller_resume.log').open('xb') as log:
 p=subprocess.Popen(['python3','-u',str(H/'controller_resume.py')],cwd=H,env=dict(os.environ,CUSTOM_CAMPAIGN=str(C),PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1'),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
print(json.dumps(dict(resumed_pid=p.pid,reruns=0,remaining=174)),flush=True)
