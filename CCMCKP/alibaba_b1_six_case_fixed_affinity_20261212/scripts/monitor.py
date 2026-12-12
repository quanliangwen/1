from pathlib import Path
import subprocess,json
W=Path(__file__).resolve().parent
code=r'''from pathlib import Path
import json
H=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_b1_six_case_fixed_affinity_20261212');C=H/'campaign'
for p in [C/'STATE.json',C/'FINAL.json',C/'CONTROLLER_FAILURE.json']:
 if p.exists():
  z=json.loads(p.read_text());print(p.name,json.dumps(z if p.name!='AUDIT.json' else {k:z[k] for k in ['valid','errors','cost','audit_seconds']}))
if C.exists():
 print('CONTROLLER_LOG',(C/'controller.log').read_text(errors='replace')[-1500:])
 rows=[json.loads(p.read_text()) for p in (C/'outcomes').glob('*.json')]
 print('RETURNED_COUNTS',{a:sum(r['arm']==a for r in rows) for a in ['original','repaired']})
 print('RC_COUNTS',{a:{str(c):sum(r['arm']==a and r['rc']==c for r in rows) for c in set(r['rc'] for r in rows if r['arm']==a)} for a in ['original','repaired']})
 print('INDIVIDUAL_AUDITS',{a:dict(done=sum(r['arm']==a and 'audit' in r for r in rows),valid=sum(r['arm']==a and r.get('audit',{}).get('valid',False) for r in rows)) for a in ['original','repaired']})
 print('AUDIT_ERRORS',[(r['identity'],r['audit']) for r in rows if r.get('audit',{}).get('errors')][:3])
 print('ARCHIVE_BYTES',sum(p.stat().st_size for p in (C/'archives').glob('*.tar.gz')))
 print('AFFINITY_DRIFTS',sum(bool(r['affinity_violations']) for r in rows))
 for p in sorted((C/'logs').glob('repaired*.log'))[:2]:print(p.name,p.read_text()[-180:])
'''
r=subprocess.run(['ssh','-o','BatchMode=yes','junhao@10.112.162.60','python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=25);assert r.returncode==0,r.stderr
(W/'LATEST_STATUS.txt').write_text(r.stdout,encoding='utf-8');print(r.stdout)
