from pathlib import Path
import os,shutil,json,importlib.util
print(json.dumps(dict(cpus=os.cpu_count(),free_gb=shutil.disk_usage('.').free/2**30,load=os.getloadavg(),gmpy2=bool(importlib.util.find_spec('gmpy2')),numpy=bool(importlib.util.find_spec('numpy')))))
p=Path('work/be_ro_b1_v24_eval_fft_cdf_nosubcap_20261210/build/CMakeCache.txt')
print('\n'.join(x for x in p.read_text().splitlines() if 'GUROBI' in x or 'CMAKE_CXX_COMPILER:' in x))
