from pathlib import Path
import subprocess,sys,os
W=Path(__file__).resolve().parent
for name in ['freeze_schemes.py','evaluate_oos.py','analyze.py','validate_final.py']:
 print('START',name,flush=True);q=subprocess.run([sys.executable,'-B',str(W/name)],cwd=W,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'));assert q.returncode==0,name;print('COMPLETED',name,flush=True)
print('ALL_FREEZE_OOS_ANALYSIS_VALIDATED',flush=True)
