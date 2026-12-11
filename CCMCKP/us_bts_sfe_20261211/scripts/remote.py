"""Task SSH transport: bind the current WLAN IPv4, never change routes."""
from pathlib import Path
import subprocess,sys
ip=subprocess.run(['powershell','-NoProfile','-Command','Get-NetIPAddress -InterfaceAlias WLAN -AddressFamily IPv4 | Select-Object -ExpandProperty IPAddress'],capture_output=True,text=True,check=True).stdout.strip().splitlines()[0]
assert all(c in '0123456789.' for c in ip) and not ip.startswith('169.254.')
script=Path(sys.argv[1]).read_bytes()
r=subprocess.run(['ssh','-b',ip,'-o','BatchMode=yes','-o','ConnectTimeout=15','-o','ServerAliveInterval=10','-o','ServerAliveCountMax=2','junhao@10.112.162.60','cd /home/junhao/quan/parallel_test_solver/CCMKCP && python3 -'],input=script,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=1200)
sys.stdout.buffer.write(r.stdout)
raise SystemExit(r.returncode)
