from pathlib import Path
from datetime import datetime,timezone
import csv,gzip,hashlib,json,os,struct,subprocess,sys,tarfile,time
import numpy as np
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT.parent;CACHE=WORK/'cache';CACHE.mkdir(exist_ok=True)
SOURCE=Path(r'E:/CCMCKP/10.28/统一/B1/数据处理/Alibaba_微服务数据_路线1跨分片去重冻结版_20261205')
DT=np.dtype([('slot','<u2'),('rt','<u2'),('timestamp','<u4'),('source_row','<u8'),('trace_index','<u4'),('rpc_index','<u4')])
CDT=np.dtype(DT.descr+[('pod_index','<u4')])
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def write(p,d):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.tmp')
 tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');os.replace(tmp,p)
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def ids(path):
 with Path(path).open('rb') as f:
  n=struct.unpack('<I',f.read(4))[0]
  for _ in range(n):
   size=struct.unpack('<I',f.read(4))[0];yield f.read(size).decode('utf-8')
  assert not f.read(1)
def scanner(mode,shard,mapping=None,out=None):
 prefix=CACHE/f'shard_{shard:02d}'
 args=[str(ROOT/'scripts/leaf_scanner_3d.exe'),mode,str(prefix),str(shard),'7']
 if mode in ['extract','candidate']:
  args += [str(ROOT/'processed/train_traceids.bin') if shard>=7 else '-',str(mapping) if mapping else '-',str(out) if out else '-']
 log=WORK/f'scanner_{shard:02d}_{mode}_{"selected" if mapping else "all"}.log';begin=time.monotonic()
 with log.open('wb') as lf:
  proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=lf,stderr=lf)
  try:
   with tarfile.open(ROOT/'raw'/f'CallGraph_{shard}.tar.gz','r:gz') as tf:
    m=next(m for m in tf if m.isfile() and m.name.endswith('.csv'));f=tf.extractfile(m);sent=0;last=0
    while True:
     b=f.read(4*1024*1024)
     if not b:break
     proc.stdin.write(b);sent+=len(b)
     if time.monotonic()-last>3:
      write(WORK/'PROGRESS.json',dict(stage=mode,shard=shard,selected_mapping=bool(mapping),csv_bytes_fed=sent,
                                     csv_bytes_total=m.size,elapsed_seconds=time.monotonic()-begin));last=time.monotonic()
   proc.stdin.close();rc=proc.wait()
   assert rc==0,(mode,shard,rc,log.read_text(errors='replace')[-1500:])
  except BaseException:proc.kill();proc.wait();raise
 print('SCAN',mode,'shard',shard,'seconds',round(time.monotonic()-begin,1),flush=True)
 return prefix
def source_guard():
 def guard(event,args):
  if event!='open' or not isinstance(args[0],(str,bytes)):return
  path=Path(args[0]).resolve()
  try:path.relative_to(SOURCE.resolve())
  except ValueError:return
  mode,flags=args[1:3]
  if (isinstance(mode,str) and any(x in mode for x in 'wax+')) or (isinstance(flags,int) and flags&3):raise PermissionError('Original source is read-only')
 sys.addaudithook(guard)
def training_guard():
 def guard(event,args):
  if event!='open' or not isinstance(args[0],(str,bytes)):return
  p=Path(args[0]);name=p.name
  if name in [f'CallGraph_{k}.tar.gz' for k in [7,8,9]]:raise PermissionError('Future raw forbidden before training freeze')
  if any(x in p.parts for x in ['future_pools','holdout','holdout_by_service']):raise PermissionError('Future pools forbidden before training freeze')
 sys.addaudithook(guard)
