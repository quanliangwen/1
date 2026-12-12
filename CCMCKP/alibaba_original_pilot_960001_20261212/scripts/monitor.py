from pathlib import Path
import subprocess
W=Path(__file__).resolve().parent
code=r'''
from pathlib import Path
import json
C=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_original_pilot_960001_20261212/campaign')
for n in ['STATE.json','FINAL.json','CONTROLLER_FAILURE.json']:
 p=C/n
 if p.exists():print(n,p.read_text())
rows=[json.loads(p.read_text()) for p in (C/'outcomes').glob('*.json')]
print('RUNS',json.dumps([dict(case=r['case']['index'],rc=r['rc'],seconds=r['whole_seconds'],peak_RSS_MiB=r['peak_rss_bytes']/2**20,audit={k:v for k,v in r.get('audit',{}).items() if k in ['valid','errors','scientific_failure','audit_seconds']}) for r in rows]))
print('CONTROLLER_LOG',(C/'controller.log').read_text(errors='replace')[-1500:])
'''
r=subprocess.run(['ssh','-o','BatchMode=yes','junhao@10.112.162.60','python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=30);assert r.returncode==0,r.stderr;(W/'LATEST_STATUS.txt').write_text(r.stdout,encoding='utf-8');print(r.stdout)
