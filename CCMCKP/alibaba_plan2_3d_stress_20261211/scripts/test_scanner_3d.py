"""Synthetic parser/window fixtures only; never mixed into real observations."""
from common_3d import *
import io
F=WORK/'scanner_fixture';F.mkdir(exist_ok=True)
header=['timestamp','traceid','service','rpc_id','rpctype','um','uminstanceid','interface','dm','dminstanceid','rt']
mapping=F/'mapping.tsv';mapping.write_text('MS_1\tMS_P1\t1199\n',encoding='utf-8')
with (F/'trainids.bin').open('wb') as f:
 f.write(struct.pack('<I',1));b=b'trainT';f.write(struct.pack('<I',len(b)));f.write(b)
def run(shard,rows,mode='extract'):
 prefix=F/f'shard{shard}';out=F/f'out{shard}_{mode}.bin';s=io.StringIO(newline='');w=csv.writer(s);w.writerow(header);w.writerows(rows);raw=s.getvalue().encode('utf-8')
 base=[str(ROOT/'scripts/leaf_scanner_3d.exe'),'parents',str(prefix),str(shard),'7']
 p=subprocess.run(base,input=raw,capture_output=True);assert p.returncode==0,p.stderr
 p=subprocess.run([base[0],mode,str(prefix),str(shard),'7',str(F/'trainids.bin') if shard>=7 else '-',str(mapping),str(out)],input=raw,capture_output=True)
 assert p.returncode==0,p.stderr
 return np.fromfile(out,dtype=CDT if mode=='candidate' else DT),read(Path(str(prefix)+'.pass2.json'))
def row(ts,trace,rpc,rt):return [ts,trace,'quoted,service',rpc,'rpc','MS_U','MS_UP','line\ninterface','MS_1','MS_P1',rt]
a,s=run(6,[row(1200000,'trainT','0',9),row(1200001,'trainT','0.1',2),row(1200002,'trainT','0.1',4),
           row(1260000,'edge','1',3),row(1200003,'decimal','1',2.5)],'candidate')
assert len(a)==1 and int(a[0]['slot'])==1199 and int(a[0]['rt'])==2
assert s['nonleaf_dropped']==1 and s['dup_valid_leaf_dropped']==1 and s['invalid_timestamp']==1 and s['noninteger_rt']==1
b,t=run(7,[row(1260000,'trainT','0.1',2),row(1260000,'futureT','1',3),row(1259999,'early','1',4)])
assert len(b)==1 and int(b[0]['timestamp'])==1260000 and int(b[0]['rt'])==3
assert t['cross_boundary_trace_dropped']==1 and t['invalid_timestamp']==1
write(ROOT/'metadata/SCANNER_UNIT_VALIDATION.json',dict(status='PASS',tests=['slot1199','RFC quoted comma and multiline',
      'same-shard observed leaf','first valid duplicate retained','training1260000exclusive','future1260000inclusive',
      'all-training-trace exclusion in future','nonintegerRT counted and excluded','candidate28byte and normal24byte layouts'],
      synthetic_fixture_only=True,fixture_observations_in_real_dataset=0))
print('SCANNER_UNIT_VALIDATION_PASS',flush=True)
