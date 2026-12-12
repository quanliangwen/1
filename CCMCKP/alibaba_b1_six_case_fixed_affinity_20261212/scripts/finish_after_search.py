from pathlib import Path
import subprocess,json,time,sys
W=Path(__file__).resolve().parent
code="from pathlib import Path; import json; C=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_b1_six_case_fixed_affinity_20261212/campaign'); p=C/'FINAL.json'; f=C/'CONTROLLER_FAILURE.json'; print(json.dumps({'final':json.loads(p.read_text()) if p.exists() else None,'failure':json.loads(f.read_text()) if f.exists() else None}))"
while True:
 r=subprocess.run(['ssh','-o','BatchMode=yes','junhao@10.112.162.60','python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=30)
 if r.returncode:print('STATUS_READ_RETRY',r.stderr[-150:],flush=True);time.sleep(20);continue
 z=json.loads(r.stdout);assert not z['failure'],z['failure']
 if z['final']:break
 time.sleep(20)
assert z['final']['terminal']==300
print('SEARCH_AND_AUDITS_TERMINAL',json.dumps(z['final']),flush=True)
for n in ['collect.py','freeze_current.py','evaluate_future.py','validate_final.py']:
 print('START',n,flush=True);r=subprocess.run([sys.executable,str(W/n)],cwd=W);assert r.returncode==0,n;print('COMPLETED',n,flush=True)
print('PASS_COLLECTION_FREEZE_FUTURE_AND_VALIDATION',flush=True)
