from pathlib import Path
import json,hashlib,shutil,zipfile,importlib.metadata
W=Path(__file__).resolve().parents[1];D=W/'repository_stage';O=Path('E:/codex/CCMCKP/us_bts_mirror_20261210_work')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def copy(src,name):
 d=D/name;d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,d)
evaluation=json.loads((W/'metadata/FINAL_EXACT_EVALUATION.json').read_text());assert evaluation['runs']==480
for p in (W/'scripts').glob('*.py'):
 if not p.name.startswith('_'):copy(p,'scripts/'+p.name)
for name in ['PROTOCOL_FROZEN.json','CALIBRATION_STATUS.json','BUILD_VERIFIED.json','REGRESSION_VERIFIED.json','INDEPENDENT_PREFLIGHT_AUDIT.json','INNER_RAW_INTEGRITY.json','COMPUTE_ENVIRONMENT.json','FINAL_EXACT_EVALUATION.json','VISUAL_QA.json','NATIVE_ARCHIVE_VERIFIED.json']:
 copy(W/'metadata'/name,'metadata/'+name)
summary={k:v for k,v in evaluation.items() if k not in ['rows','paired']};(D/'metadata/RESULTS_SUMMARY.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')
for p in (W/'inner_2022/scripts').glob('*.py'):copy(p,'inner_2022/scripts/'+p.name)
for p in (W/'inner_2022/metadata').glob('*.json'):copy(p,'inner_2022/metadata/'+p.name)
for p in (W/'metadata').glob('*.patch'):copy(p,'patches/'+p.name)
for p in (W/'solver_source').rglob('*'):
 if p.is_file():copy(p,'solver_source/'+p.relative_to(W/'solver_source').as_posix())
deps={k:importlib.metadata.version(k) for k in ['numpy','pandas','gmpy2','matplotlib','curl_cffi']}
(D/'requirements.txt').write_text(''.join(k+'=='+v+'\n' for k,v in deps.items()),encoding='utf-8',newline='\n')
repro=dict(scope='The processed final dataset is byte-identical to prior frozen BTS benchmark; copied into final_dataset in the bundle. No new raw ZIP copies. 2022-only inner pools included; no inner validation pool was generated.',previous_dataset_commit='3df95583e5683c45f3b5f4dcbc296a37f79b853f',previous_release='https://github.com/quanliangwen/1/releases/tag/ccmckp-us-bts-official-products-20261210',packages=deps)
(D/'metadata/DATA_PROVENANCE.json').write_text(json.dumps(repro,indent=2),encoding='utf-8',newline='\n')
files={p.relative_to(D).as_posix():sha(p) for p in D.rglob('*') if p.is_file() and p.name not in ['REPOSITORY_SHA256.json','DELIVERY_ASSET.json']}
(D/'REPOSITORY_SHA256.json').write_text(json.dumps(files,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')
package=dict(files);package['REPOSITORY_SHA256.json']=sha(D/'REPOSITORY_SHA256.json')
extra=[]
for p in (W/'inner_2022/processed').rglob('*'):
 if p.is_file():extra.append((p,'inner_2022/processed/'+p.relative_to(W/'inner_2022/processed').as_posix()))
for p in (O/'processed').rglob('*'):
 if p.is_file():extra.append((p,'final_dataset/processed/'+p.relative_to(O/'processed').as_posix()))
extra += [(W/'metadata/CAMPAIGN_RESULTS.json','metadata/CAMPAIGN_RESULTS.json'),(W/'B1_SFE_30seeds_native_campaign.tar.gz','B1_SFE_30seeds_native_campaign.tar.gz')]
extra += [(O/'metadata'/name,'final_dataset/metadata/'+name) for name in ['RAW_PRODUCT_SHA256SUMS.json','RAW_RELEASE_VERIFIED.json']]
extra.append((O/'DATASET_METADATA.json','final_dataset/DATASET_METADATA.json'))
for p,name in extra:package[name]=sha(p)
out=W/'CCMCKP_US_BTS_B1_SFE_20261211.zip'
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted(D.rglob('*')):
  if p.is_file() and p.name!='DELIVERY_ASSET.json':z.write(p,p.relative_to(D).as_posix())
 for p,name in extra:z.write(p,name)
 z.writestr('PACKAGE_CONTENT_SHA256.json',json.dumps(package,ensure_ascii=False,indent=2))
with zipfile.ZipFile(out) as z:
 assert z.testzip() is None
 for name,h in package.items():assert hashlib.sha256(z.read(name)).hexdigest()==h,name
info=dict(name=out.name,bytes=out.stat().st_size,sha256=sha(out),files=len(package),repository_files=len(files)+1)
(W/'metadata/PACKAGE_VERIFIED.json').write_text(json.dumps(info,indent=2),encoding='utf-8',newline='\n');print(json.dumps(info),flush=True)
