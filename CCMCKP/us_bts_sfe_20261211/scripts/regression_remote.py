from pathlib import Path
import json,subprocess,os,time,hashlib
from concurrent.futures import ThreadPoolExecutor
H=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/us_bts_sfe_20261211');R=H/'regression';R.mkdir(exist_ok=False)
new=H/'build/ccmckp_s10';old=H.parent/'be_ro_b1_v24_eval_fft_cdf_nosubcap_20261210/build/ccmckp_s10'
case=json.loads((H/'final_benchmarks/CASES_BTS.json').read_text())[0]
def run(name,binary,extra):
 out=R/name;cmd=[str(binary),'--instance',str(H/'final_benchmarks'/case['instance']),'--capacity',str(case['tmax']),'--seed','960001','--out',str(out),'--seconds','600','--search-flow','be_ro_pure','--local-phases','none','--manifest',str(H/'final_benchmarks/BENCHMARK_MANIFEST.json')]+extra
 started=time.monotonic();env=dict(os.environ,CCMCKP_LAUNCH_MONOTONIC=str(started),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
 r=subprocess.run(cmd,capture_output=True,text=True,env=env,timeout=605);(R/(name+'.log')).write_text(r.stdout+r.stderr)
 result=json.loads((out/'RESULT.json').read_text()) if (out/'RESULT.json').exists() else None
 raw=json.loads((out/'S10_search.json').read_text()) if (out/'S10_search.json').exists() else {}
 row=dict(name=name,returncode=r.returncode,whole_seconds=time.monotonic()-started,result=result,sfe=raw.get('BE_RO_model',{}).get('sfe'),retained=raw.get('BE_RO_model',{}).get('sfe_retained_candidates'))
 (R/(name+'.summary.json')).write_text(json.dumps(row,indent=2));print(json.dumps(dict(name=name,rc=r.returncode,seconds=row['whole_seconds'],cost=result.get('cost') if result else None,sfe=row['sfe'])),flush=True);return row
rows=[run('original_nominal',old,[]),run('modified_default',new,[]),run('modified_explicit_0990',new,['--p-in','990/1000'])]
def signature(row):
 j=row['result'];assert j is not None;return (j['selection'],j['cost'],*[j['certificate'][k] for k in ['lower_numerator','upper_numerator','denominator']])
assert signature(rows[0])==signature(rows[1])==signature(rows[2]),'Nominal regression mismatch'
with ThreadPoolExecutor(max_workers=2) as pool:rows+=list(pool.map(lambda x:run(*x),[('sfe_0995',new,['--sfe-archive','1','--p-out','995/1000']),('tightened_0995',new,['--p-in','995/1000'])]))
for row in rows[3:]:
 if row['result']:
  c=row['result']['certificate'];assert int(c['lower_numerator'])*1000>=int(c['denominator'])*995
  assert not row['result']['lss_called']
 if row['name']=='sfe_0995':
  assert row['sfe'] is not None
  if row['retained']:
   candidates=[c for c in row['retained'] if int(c['certificate']['lower_numerator'])*1000>=int(c['certificate']['denominator'])*995]
   assert bool(candidates)==bool(row['result'])
   if candidates:assert row['result']['cost']==min(c['cost'] for c in candidates)
out=dict(status='PASS',nominal_original_default_explicit_identical=True,smoke_only_excluded_from_campaign=True,rows=rows,binary_sha256=hashlib.sha256(new.read_bytes()).hexdigest())
(H/'REGRESSION_VERIFIED.json').write_text(json.dumps(out,indent=2));print('REGRESSION_PASS',flush=True)
