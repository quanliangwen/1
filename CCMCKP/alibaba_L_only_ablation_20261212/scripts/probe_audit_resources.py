from pathlib import Path
import subprocess
W=Path(__file__).resolve().parent
code=r'''
from pathlib import Path
import json,os
C=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_L_only_ablation_20261212/campaign');pid=json.loads((C/'LAUNCH.json').read_text())['pid'];hz=os.sysconf('SC_CLK_TCK');up=float(Path('/proc/uptime').read_text().split()[0]);rows=[]
for p in Path('/proc').glob('[0-9]*'):
 try:
  x=(p/'stat').read_text().rsplit(')',1)[1].split()
  if int(x[1])!=pid:continue
  cmd=(p/'cmdline').read_bytes().replace(b'\0',b' ').decode(errors='replace')
  if 'audit_repaired.py' not in cmd:continue
  elapsed=up-int(x[19])/hz;cpu=(int(x[11])+int(x[12]))/hz
  rows.append(dict(pid=int(p.name),parent=int(x[1]),pgid=int(x[2]),nice=int(x[16]),elapsed=elapsed,cpu=cpu,cpu_per_wall=cpu/max(.01,elapsed)))
 except OSError:pass
cg=Path('/proc/%d/cgroup'%pid).read_text();quotas={}
for line in cg.splitlines():
 parts=line.split(':',2)
 if len(parts)==3 and parts[0]=='0':
  root=Path('/sys/fs/cgroup');q=root/parts[2].lstrip('/')
  while str(q).startswith(str(root)):
   for n in ['cpu.max','cpu.weight','cpuset.cpus.effective']:
    p=q/n
    if p.exists():quotas[str(p)]=p.read_text().strip()
   if q==root:break
   q=q.parent
print(json.dumps(dict(controller_pid=pid,auditors=rows,mean_cpu_per_wall=sum(x['cpu_per_wall'] for x in rows)/len(rows) if rows else None,cgroup=cg,quota_files=quotas,load=Path('/proc/loadavg').read_text().strip())),flush=True)
'''
q=subprocess.run(['ssh','-o','BatchMode=yes','junhao@10.112.162.60','python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=30);assert q.returncode==0,q.stderr;(W/'AUDIT_SCHEDULING_PROBE.json').write_text(q.stdout,encoding='utf-8');print(q.stdout)
