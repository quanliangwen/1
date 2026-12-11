"""Attach the 13 frozen raw files read-only by usage; never modify their attributes.

python -B scripts/rehydrate_raw.py --source PATH_TO_ORIGINAL_DATASET
"""
from pathlib import Path
import argparse,hashlib,json,os,shutil
ROOT=Path(__file__).resolve().parents[1]
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(8*1024*1024),b''):h.update(chunk)
 return h.hexdigest()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);a=p.parse_args()
 meta=json.loads((ROOT/'DATASET_METADATA.json').read_text(encoding='utf-8'));assert meta['schema']=='Alibaba_CCMCKP_Plan2_3DStress_v1'
 src=a.source/'raw' if (a.source/'raw').is_dir() else a.source
 assert src.resolve()!=(ROOT/'raw').resolve(),'Supply a distinct existing original raw directory'
 (ROOT/'raw').mkdir(exist_ok=True)
 for item in meta['raw_files']:
  source=src/item['name'];target=ROOT/'raw'/item['name']
  assert source.stat().st_size==item['bytes'] and digest(source)==item['sha256']
  if not target.exists():
   try:os.link(source,target)
   except OSError:shutil.copyfile(source,target)
  assert target.stat().st_size==item['bytes'] and digest(target)==item['sha256']
  print('RAW_ATTACHED',item['name'])
