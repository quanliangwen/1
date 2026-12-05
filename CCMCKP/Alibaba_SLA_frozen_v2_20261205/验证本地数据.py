"""Read-only v2 verification. Hashes, provenance, exact SLA counts, and v1 immutability."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import argparse,csv,hashlib,json,pickle,time
import numpy as np

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def exact_convolution(arrays,K):
 """Independent checker: NumPy object-array convolution of integer histograms."""
 dp=np.array([1],dtype=object);den=1
 for a in arrays:
  cnt=Counter(map(int,a));limit=min(K,max(cnt));hist=np.zeros(limit+1,dtype=object)
  for v,c in cnt.items():
   if v<=limit:hist[v]=c
  dp=np.convolve(dp,hist)[:K+1];den*=len(a)
 return list(dp),den
def verify(root,source=None):
 began=time.monotonic();manifest=read(root/'SHA256SUMS.json');cache={}
 for i,(n,q) in enumerate(manifest.items()):
  p=root/n;s=p.stat();assert s.st_size==q['bytes'],n;k=(s.st_dev,s.st_ino,s.st_size)
  if k not in cache:cache[k]=sha(p)
  assert cache[k]==q['sha256'],n
  if i%1500==0:print('SHA256',i,flush=True)
 extras={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}-set(manifest)
 assert extras<={'SHA256SUMS.json','交付校验结果.json'},extras
 info=read(root/'DATASET_METADATA.json');assert info['SLA_status']=='PASS_EXACT_CDF_UNIFIED_INTEGER_V2'
 parent=read(root/'metadata/PARENT_V1_SHA256SUMS.json')
 assert sha(root/'metadata/PARENT_V1_SHA256SUMS.json')==info['parent_v1_manifest_sha256']
 allowed={'DATASET_METADATA.json','README_数据说明.md','验证本地数据.py','processed/benchmarks/BENCHMARK_MANIFEST.json','processed/benchmarks/CASES.json'}
 allowed.update(f'processed/benchmarks/ALI_{m}_10_500_/instance_meta.json' for m in [10,20,30,50])
 changed=[];unchanged=0
 for n,q in parent.items():
  assert n in manifest,n
  if manifest[n]['sha256']!=q['sha256']:
   assert n in allowed,('Unexpected modification',n);changed.append(n)
  else:unchanged+=1
 assert set(changed)==allowed,(changed,allowed)
 if source:
  assert sha(source/'SHA256SUMS.json')==info['parent_v1_manifest_sha256']
  # Unchanged v2 files were hashed above; shared inode identity proves the same
  # v1 bytes. Read any source file that is independent or intentionally changed.
  for n,q in parent.items():
   p=source/n;assert p.stat().st_size==q['bytes'],n
   if not p.samefile(root/n):assert sha(p)==q['sha256'],n
 bm=read(root/'processed/benchmarks/BENCHMARK_MANIFEST.json');case_rows=read(root/'processed/benchmarks/CASES.json')
 assert len(case_rows)==8
 expectations={10:(185,287,211,242),20:(213,341,245,284),30:(225,368,261,304),50:(269,555,341,427)}
 verified=[];training_options=0
 for m,(Le,Ue,te,loosee) in expectations.items():
  name=f'ALI_{m}_10_500_';d=root/'processed/benchmarks'/name;meta=read(d/'instance_meta.json')
  groups=pickle.loads((d/'node_to_factor.pkl').read_bytes());assert groups=={i:[j*m+i for j in range(10)] for i in range(m)}
  costs=np.loadtxt(d/'cost.txt');assert len(costs)==m*10 and np.all(np.isfinite(costs)) and np.all(costs>0)
  for n,h in bm[name].items():assert manifest[f'processed/benchmarks/{name}/{n}']['sha256']==h
  assert set(bm[name])=={p.name for p in d.iterdir() if p.is_file()}
  arrays=[]
  for fid in range(m*10):
   a=np.loadtxt(d/f'{fid}_sample.txt');assert len(a)==500 and np.all(np.isfinite(a)) and np.all(a>0) and np.all(a==np.floor(a))
   assert not (d/f'{fid}_holdout.txt').exists();arrays.append(a.astype(np.int64));training_options+=1
  safe=[min(g,key=lambda f:(float(arrays[f].mean()+2.33*arrays[f].std(ddof=0)),f)) for g in groups.values()]
  cheap=[min(g,key=lambda f:(costs[f],f)) for g in groups.values()]
  dp,den=exact_convolution([arrays[f] for f in safe],max(Ue,loosee)-1)
  dc,denc=exact_convolution([arrays[f] for f in cheap],max(Ue,loosee)-1);assert den==denc==500**m
  assert sum(dp[:Le])*200>=den*199 and sum(dp[:Le-1])*200<den*199
  assert sum(dc[:Ue])*20>=den*19 and sum(dc[:Ue-1])*20<den*19
  assert meta['T_tight']==te==(3*Le+Ue+3)//4
  assert meta['T_loose']==loosee==(9*Le+11*Ue+19)//20
  report=meta['SLA_exact_verification'];assert report['safe_selection']==safe and report['cheap_selection']==cheap
  for intensity,T in [('tight',te),('loose',loosee)]:
   ns,nc=sum(dp[:T]),sum(dc[:T]);assert ns*200>=den*199 and nc*20<den*19
   row=next(c for c in case_rows if c['instance']==name and c['intensity']==intensity)
   assert row['tmax']==T and row['strict_event']=='sum<T'
   for label,n in [('safe',ns),('cheap',nc)]:
    p=row[label+'_exact_probability'];assert int(p['numerator'])==n and int(p['denominator'])==den
   verified.append({'instance':name,'intensity':intensity,'T':T,'safe_probability':ns/den,'cheap_probability':nc/den})
  print('EXACT_SLA',name,'PASS',flush=True)
 future_info=read(root/'metadata/STEP1_FUTURE_EXTENSION_POOL.json');future_count=0
 assert len(future_info['tiers'])==500
 for q in future_info['tiers']:
  dm,j=q['dm'],q['tier'];p=root/'processed/future_pools'/f'{dm}_tier{j:02d}.npz'
  assert manifest[p.relative_to(root).as_posix()]['sha256']==q['sha256']
  with np.load(p) as a:
   order=np.lexsort((a['source_row'],a['timestamp']));txt=root/'processed/holdout_by_service'/dm/f'tier_{j:02d}_holdout.txt';v=np.loadtxt(txt)
   assert len(v)==q['holdout_n']>=500 and np.array_equal(v,a['rt'][order])
   assert np.all(a['timestamp']>=90000) and np.all(a['timestamp']<1800000);future_count+=len(v)
 with (root/'数据索引.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
 links=0
 for r in rows:
  assert manifest[r['holdout_file']]['sha256']==manifest[r['canonical_holdout_file']]['sha256']==r['holdout_sha256']
  links+=(root/r['holdout_file']).samefile(root/r['canonical_holdout_file'])
 assert len(rows)==training_options==1100 and future_count==info['unique_future_observations']==25582945
 raw={p.name for p in (root/'raw').iterdir()};assert raw=={q['name'] for q in info['raw_files']} and len(raw)==13
 assert not info['original_sources_modified'] and info['algorithm_runs_started']==0
 audit=read(root/'metadata/V1_BASELINE_CONTENT_AUDIT.json')
 return {'status':'PASS','utc':datetime.now(timezone.utc).isoformat(),'all_manifest_files_SHA_verified':len(manifest),
  'manifest_sha256':sha(root/'SHA256SUMS.json'),'parent_v1_manifest_sha256':info['parent_v1_manifest_sha256'],
  'unchanged_parent_files':unchanged,'intentionally_changed_parent_files':changed,'SLA_v2_all8_pass':True,'SLA_status':info['SLA_status'],
  'independent_exact_integer_convolution_verification':'PASS','cases':verified,'raw_files':13,'training_options':1100,
  'unique_future_options':500,'unique_future_observations':future_count,'future_roundtrip_verification':'PASS',
  'observed_future_hardlinks':links,'byte_identical_fallback_copies':len(rows)-links,
  'v1_content_unchanged':True if source else 'Check requires --source',
  'v1_original_verifier_status':audit['original_verifier_status'],
  'baseline_exception':'Preexisting v1 physical hardlink declaration mismatch; all source content hashes pass.',
  'solver_executed':False,'elapsed_seconds':time.monotonic()-began}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent);p.add_argument('--source',type=Path);p.add_argument('--report',type=Path)
 a=p.parse_args();result=verify(a.root,a.source)
 if a.report:a.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(result,ensure_ascii=False),flush=True)
