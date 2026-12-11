"""SSH stdin helper bound to the currently observed WLAN IPv4; no route/config changes."""
from pathlib import Path
import subprocess,sys
script=Path(sys.argv[1]).read_bytes()
result=subprocess.run(['ssh','-b','10.129.19.101','-o','BatchMode=yes','-o','ConnectTimeout=15','-o','ServerAliveInterval=10','-o','ServerAliveCountMax=2',
 'junhao@10.112.162.60','cd /home/junhao/quan/parallel_test_solver/CCMKCP && python3 -'],input=script,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=1200)
sys.stdout.buffer.write(result.stdout)
raise SystemExit(result.returncode)
