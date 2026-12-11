"""Verify all packaged file hashes and native benchmark structure; optional NPZ audit."""
from pathlib import Path
import argparse,json,pickle,hashlib,math
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--arrays',action='store_true');a=p.parse_args();root=a.root
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(8<<20),b''):h.update(b)
 return h.hexdigest()
manifest=json.loads((root/'PACKAGE_MANIFEST_SHA256.json').read_text(encoding='utf-8'))
for rel,h in manifest.items():assert sha(root/rel)==h,rel
bench=root/'processed/benchmarks';cases=json.loads((bench/'CASES_BTS.json').read_text());assert len(cases)==8
assert not any('holdout' in x.name.lower() for x in bench.rglob('*'))
for folder in sorted(bench.glob('BTS_*')):
 meta=json.loads((folder/'instance_meta.json').read_text());groups=pickle.loads((folder/'node_to_factor.pkl').read_bytes());n=len(meta['options'])
 assert len(groups)==meta['m'] and sorted(x for g in groups.values() for x in g)==list(range(n))
 costs=(folder/'cost.txt').read_text().splitlines();assert len(costs)==n and all(math.isfinite(float(x)) and float(x)>0 for x in costs)
 for fid in range(n):
  rows=(folder/f'{fid}_sample.txt').read_text().splitlines();assert len(rows)==500 and all(x.isdigit() for x in rows)
if a.arrays:
 import numpy as np
 totals={}
 for name,years in [('train',{2022,2023}),('holdout',{2024})]:
  files=list((root/f'processed/{name}_pools').glob('*.npz'));assert len(files)==533;count=0
  for f in files:
   z=np.load(f,allow_pickle=False);assert set(z.files)=={'flight_date','arr_delay_min'}
   assert set(z['flight_date']//10000)<=years and len(z['flight_date'])==len(z['arr_delay_min'])
   assert (z['arr_delay_min']>=0).all() and np.equal(z['arr_delay_min'],np.floor(z['arr_delay_min'])).all();count+=len(z['flight_date'])
  totals[name]=count
 assert totals=={'train':1756822,'holdout':846773};print('NPZ totals',totals)
print('PASS',len(manifest),'file SHA256 checks; 4 native folders and 8 cases')
