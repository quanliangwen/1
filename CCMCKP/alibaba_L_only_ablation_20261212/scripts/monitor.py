from pathlib import Path
import subprocess
W=Path(__file__).resolve().parent
code=r'''
from pathlib import Path
import json
C=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_L_only_ablation_20261212/campaign')
for n in ['STATE.json','FINAL.json','CONTROLLER_FAILURE.json']:
 p=C/n
 if p.exists():print(n,p.read_text())
rows=[json.loads(p.read_text()) for p in (C/'outcomes').glob('*.json')];done=[r for r in rows if 'audit' in r]
print('COUNTS',json.dumps(dict(returned=len(rows),return_codes={str(k):sum(r['rc']==k for r in rows) for k in sorted({r['rc'] for r in rows})},audited=len(done),valid=sum(r['audit']['valid'] for r in done),affinity_drift=sum(bool(r['affinity_violations']) for r in rows),over600=sum(r['whole_seconds']>600 for r in rows),archives_bytes=sum(p.stat().st_size for p in (C/'archives').glob('*.tar.gz')),audit_errors=[dict(id=r['identity'],errors=r['audit']['errors']) for r in done if r['audit']['errors']][:3])))
print('CONTROLLER_LOG',(C/'controller.log').read_text(errors='replace')[-1500:])
'''
q=subprocess.run(['ssh','-o','BatchMode=yes','junhao@10.112.162.60','python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=30);assert q.returncode==0,q.stderr;(W/'LATEST_STATUS.txt').write_text(q.stdout,encoding='utf-8');print(q.stdout)
